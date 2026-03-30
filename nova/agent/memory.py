from __future__ import annotations

import datetime
from typing import List, Optional

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
)

from nova.common.logger import get_logger
from nova.common.models import Thread
from nova.store.store import ReadableStore, ReadWriteStore

logger = get_logger(__name__)

_MIN_MESSAGES = 4  # at least 2 user–assistant exchanges

_EXTRACT_PROMPT = """\
You are a memory extraction assistant. Analyze the following conversation and \
extract important long-term memories that should be preserved across sessions.

Extract ONLY facts worth remembering for future conversations. Categorize them:

1. **User Preferences** — How the user likes to work, language, tool preferences
2. **Project Facts** — Key technical decisions, architecture, important context
3. **Decisions** — Significant decisions made during the conversation (include date)

Rules:
- One concise line per fact
- Skip trivial or temporary information
- Skip information only relevant to the immediate task
- If nothing is worth remembering, respond with exactly: NO_NEW_MEMORIES
- Use today's date ({today}) for any decisions

Output format (no fences, no extra text):

## User Preferences
- fact

## Project Facts
- fact

## Decisions
- [{today}] decision description
"""

_MERGE_PROMPT = """\
You are a memory management assistant. Merge NEW memories into the EXISTING \
memory file.

Rules:
- Remove duplicates (keep the more detailed version)
- Keep all unique facts from both sources
- Maintain three sections: User Preferences, Project Facts, Decisions
- Decisions ordered by date (newest first)
- One concise line per fact
- Output ONLY the merged markdown (starting with "# Agent Memory")

EXISTING MEMORY:
{existing}

NEW MEMORIES:
{new}
"""


class MemoryManager:
    """Summarize thread conversations and persist to long-term Markdown memory.

    Lifecycle::

        conversation messages
              ↓  (LLM extract)
        structured facts
              ↓  (LLM merge + dedup)
        MEMORY.md  →  loaded by DeepAgent on next session
    """

    MEMORY_KEY = "MEMORY"  # stored as MEMORY.md

    def __init__(
        self,
        conversation_store: ReadableStore,
        knowledge_store: ReadWriteStore,
        model: Optional[str] = None,
        llm: Optional[BaseChatModel] = None,
    ) -> None:
        self._conversation_store = conversation_store
        self._knowledge_store = knowledge_store
        self._model_spec = model
        self._llm = llm

    @property
    def conversation_store(self) -> ReadableStore:
        """Expose the conversation store for external consumers."""
        return self._conversation_store

    @property
    def knowledge_store(self) -> ReadWriteStore:
        """Expose the knowledge store for external consumers."""
        return self._knowledge_store

    def _get_llm(self) -> BaseChatModel:
        if self._llm is None:
            spec = self._model_spec or "google_genai:gemini-2.5-flash"
            if ":" in spec:
                provider, model_name = spec.split(":", 1)
                self._llm = init_chat_model(model_name, model_provider=provider)
            else:
                self._llm = init_chat_model(spec)
        return self._llm

    async def summarize_and_save(self, thread: Thread) -> bool:
        """Summarize a thread and merge into MEMORY.md.

        Returns ``True`` if new memories were persisted.
        """
        thread_id = thread.thread_id

        # 1. Retrieve conversation
        state = await self._conversation_store.aget(thread_id)
        if not state:
            logger.debug("No state for thread %s — skipping", thread_id)
            return False

        messages: list = state.get("messages", [])
        if len(messages) < _MIN_MESSAGES:
            logger.debug(
                "Thread %s too short (%d msgs) — skipping",
                thread_id,
                len(messages),
            )
            return False

        # 2. LLM: extract structured facts
        new_memories = await self._extract_memories(messages)
        if not new_memories:
            return False

        # 3. Load existing MEMORY.md
        existing = await self._knowledge_store.aget(self.MEMORY_KEY)
        existing_content = existing.get("content", "") if existing else ""

        # 4. Merge (LLM dedup) or create fresh
        if existing_content.strip():
            merged = await self._merge_memories(existing_content, new_memories)
        else:
            merged = f"# Agent Memory\n\n{new_memories}"

        # 5. Persist
        await self._knowledge_store.aput(self.MEMORY_KEY, {"content": merged})
        return True

    async def _extract_memories(
        self, 
        messages: List[BaseMessage]
    ) -> Optional[str]:
        conversation_text = self._format_messages(messages)
        if len(conversation_text) < 100:
            return None

        today = datetime.date.today().isoformat()
        llm = self._get_llm()

        response = await llm.ainvoke(
            [
                SystemMessage(content=_EXTRACT_PROMPT.format(today=today)),
                HumanMessage(
                    content=f"Conversation:\n\n{conversation_text}"
                ),
            ]
        )

        result = self._strip_fences(response.content.strip())
        if "NO_NEW_MEMORIES" in result:
            logger.debug("LLM found no new memories")
            return None
        return result or None

    async def _merge_memories(self, existing: str, new: str) -> str:
        """LLM call: merge existing + new memories with dedup."""
        llm = self._get_llm()
        response = await llm.ainvoke(
            [
                SystemMessage(
                    content=_MERGE_PROMPT.format(existing=existing, new=new)
                ),
            ]
        )
        return self._strip_fences(response.content.strip())

    @staticmethod
    def _strip_fences(text: str) -> str:
        """Remove markdown code fences if the LLM wrapped its output."""
        if text.startswith("```"):
            lines = text.split("\n")
            end = -1 if lines[-1].strip().startswith("```") else len(lines)
            return "\n".join(lines[1:end]).strip()
        return text

    @staticmethod
    def _format_messages(
        messages: List[BaseMessage],
        max_chars: int = 30_000,
    ) -> str:
        """Convert message list to readable text for the summarisation LLM.
        Only summarizes Human and AI messages, skipping tools, system prompts, etc.
        """
        parts: list[str] = []
        for msg in messages:
            if isinstance(msg, HumanMessage):
                role = "User"
            elif isinstance(msg, AIMessage):
                role = "Assistant"
            else:
                continue 

            content = msg.content
            if isinstance(content, list):
                content = " ".join(
                    block.get("text", "")
                    if isinstance(block, dict)
                    else str(block)
                    for block in content
                )
            if content:
                parts.append(f"**{role}**: {content}")

        text = "\n\n".join(parts)
        # Keep the most recent portion if too long
        if len(text) > max_chars:
            text = text[-max_chars:]
        return text
