from __future__ import annotations
from pathlib import Path
from typing import (
    AsyncIterator,
    List, 
    Dict, 
    Any, 
    Optional,
    Union,
    TYPE_CHECKING
)

from langchain_core.messages import (
    AIMessage,
    HumanMessage, 
    ToolMessage
)
from langchain_core.tools import StructuredTool
from deepagents import create_deep_agent
from deepagents.backends import LocalShellBackend

from nova.common.logger import get_logger
from nova.common.models import Thread
from nova.agent.formatter import AgentEventFormatter
from nova.agent.token import TokenManager
from nova.store import (
    ReadableStore, 
    KnowledgeStore, 
    SqliteStateStore, 
    MarkdownMemoryStore
)

logger = get_logger(__name__)

_fmt = AgentEventFormatter()

if TYPE_CHECKING:
    from nova.agent.memory import MemoryManager


class NovaDeepAgent:
    
    def __init__(
        self,
        tools: Optional[List[StructuredTool]] = None,
        skills: Optional[List[str]] = None,
        token_manager: Optional[TokenManager] = None,
        memory_manager: Optional[MemoryManager] = None,
        system_prompt: Optional[str] = None,
        **kwargs
    ):
        """Initialize Nova DeepAgent with pluggable memory stores.
        
        Memory Architecture:
        - Conversation Store: Handles message/state persistence (use SqliteStore for SQLite)
        - Knowledge Store: Handles cross-session knowledge (use MarkdownMemoryStore for files)
        
        Args:
            tools: List of LangChain StructuredTool instances.
                Tools must be assembled and injected externally by the caller.
            skills: List of skill directory paths to pass into DeepAgent.
            token_manager: TokenManager for tracking token usage.
            memory_manager: MemoryManager that holds both conversation store
                and knowledge store.  When provided, stores are extracted from
                it automatically.
            system_prompt: Custom system prompt for the agent
            
            **kwargs: Additional arguments to pass to create_deep_agent:
                - model: Specific LLM model to use (default: auto-select)
                - middleware: List of middleware functions
                - subagents: List of subagent configurations
                - response_format: Response format specification
                - context_schema: Context schema type
                - store: BaseStore for additional storage
                - backend: Backend protocol or factory (default: StateBackend)
                - interrupt_on: Interrupt configuration for human-in-the-loop
                - debug: Enable debug mode
                - name: Agent name
                - cache: Cache configuration
            
        Multi-turn Conversation:
            Use thread_id in invoke() to maintain conversation context:
            ```python
            agent = NovaDeepAgent()
            await agent.run("Hello", thread_id="user123-session1")
            await agent.run("Continue", thread_id="user123-session1")
            ```
        
        Note:
            DeepAgent automatically selects LLM based on environment variables:
            - ANTHROPIC_API_KEY → Uses Claude
            - OPENAI_API_KEY → Uses GPT
            - GOOGLE_API_KEY → Uses Gemini
        """
        self.kwargs = kwargs

        # Extract stores from memory_manager so all components share
        # the same instances; create defaults only as a last resort.
        if memory_manager:
            self._conversation_store = memory_manager.conversation_store
            self._knowledge_store = memory_manager.knowledge_store
        else:
            self._conversation_store = SqliteStateStore()
            self._knowledge_store = MarkdownMemoryStore()

        self.token_manager = token_manager
        self.memory_manager = memory_manager

        self.skill_paths = skills if skills else None
        
        self.tools = tools or []
        self.system_prompt = system_prompt
        
        self.agent = None
        self._initialized = False
        
    @property
    def conversation_store(self) -> ReadableStore:
        """Get the conversation store instance."""
        return self._conversation_store
    
    @property
    def knowledge_store(self) -> KnowledgeStore:
        """Get the knowledge store instance."""
        return self._knowledge_store
    
    async def _ensure_initialized(self) -> None:
        if self._initialized:
            return

        await self.conversation_store.initialize()
        if self.token_manager:
            await self.token_manager.initialize()

        self.agent = self._create_agent(self.tools)
        self._initialized = True
    
    def _create_agent(
        self, 
        tools: List[StructuredTool]
    ):
        """Create the DeepAgent instance with memory and context management.
        
        Context Management Strategy:
        - DeepAgent's SummarizationMiddleware automatically handles token limits
        - Triggers summarization when context grows too large
        - Preserves recent messages while summarizing older ones
        - Configurable via model-specific defaults
        
        Args:
            tools: List of StructuredTool instances to provide to agent
            
        Returns:
            Compiled DeepAgent graph
        """
        project_root = Path.cwd()

        config = {
            "tools": tools,
            "system_prompt": self.system_prompt,
            "backend": LocalShellBackend(
                root_dir=project_root, 
                virtual_mode=True, 
                inherit_env=True
            ),
        }
        
        if self.skill_paths:
            config["skills"] = self.skill_paths
        
        if self.knowledge_store:
            knowledge_paths = self.knowledge_store.get_file_paths()
            if knowledge_paths:
                existing = config.get("memory", [])
                config["memory"] = existing + knowledge_paths

        config["checkpointer"] = self.conversation_store.get_checkpointer()
        config.update({k: v for k, v in self.kwargs.items() if k != "memory"})
        
        if "memory" in self.kwargs:
            existing = config.get("memory", [])
            config["memory"] = existing + self.kwargs["memory"]
        
        return create_deep_agent(**config)
    
    async def arun(
        self,
        query: str,
        thread: Optional[Thread] = None,
        stream: bool = False,
        display_process: bool = False,
        max_iterations: int = 50,
    ) -> Union[Dict[str, Any], AsyncIterator[Dict[str, Any]]]:
        """Execute a query, optionally streaming the response.

        Args:
            query: User query to process.
            thread: Thread for conversation continuity.
            stream: If ``True`` return an async iterator of events;
                    if ``False`` return a single result dict.
            display_process: If ``True`` print intermediate steps
                (tool calls, results, middleware) to the console.
            max_iterations: Maximum agent loop iterations
                (LangGraph ``recursion_limit``). Each tool-call cycle
                ≈ 2 steps, so 50 allows ~25 tool rounds.

        Returns:
            * ``stream=False`` → ``Dict`` with keys: query, response,
              messages, thread_id, usage.
            * ``stream=True``  → ``AsyncIterator`` yielding agent events.
        """
        if stream:
            return self._stream(
                query,
                max_iterations,
                thread=thread,
                display_process=display_process,
            )
        return await self._invoke(
            query,
            max_iterations,
            thread=thread,
            display_process=display_process,
        )

    async def _invoke(
        self,
        query: str,
        max_iterations: int,
        thread: Optional[Thread] = None,
        display_process: bool = False
    ) -> Dict[str, Any]:
        """Execute a query using the DeepAgent with memory support.
        
        Multi-turn Conversation:
            Provide thread to maintain conversation context across multiple calls:
            - Same thread = continues previous conversation
            - Different thread = starts new conversation
            - No thread = stateless (no memory)
        
        Args:
            query: User query to process
            max_iterations: Maximum agent loop iterations
            thread: Thread for conversation continuity
            display_process: If ``True`` print intermediate steps
        Returns:
            Dict containing:
                - query: Original query
                - response: Agent's response text
                - messages: Full message history
                - thread_id: Thread identifier used
        """
        await self._ensure_initialized()
        
        config = {"recursion_limit": max_iterations}
        thread_id = thread.thread_id if thread else None
        
        if thread_id and self.conversation_store:
            config["configurable"] = {"thread_id": thread_id}
        
        input_data = {"messages": [HumanMessage(content=query)]}
        
        if display_process:
            print(f"Thread ID: {thread_id}")
            result = await self._invoke_with_display(input_data, config)
        else:
            result = await self.agent.ainvoke(input_data, config=config)
        
        response_message = self._extract_response(result)

        usage_metadata = self.token_manager.extract_usage(result)
        
        if thread_id and usage_metadata:
            await self.token_manager.save_usage_stats(thread_id, usage_metadata)
        
        return {
            "query": query,
            "response": response_message,
            "messages": result["messages"],
            "thread_id": thread_id,
            "usage": usage_metadata
        }

    async def _invoke_with_display(
        self,
        input_data: Dict[str, Any],
        config: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Run agent with pretty-printed process output.

        Internally uses ``astream(stream_mode=["updates", "values"])``
        so each graph step is formatted and printed in real-time.
        """
        _fmt.print_header()

        last_values: Dict[str, Any] | None = None

        async for mode, chunk in self.agent.astream(
            input_data, 
            config=config, 
            stream_mode=["updates", "values"]
        ):
            if mode == "updates":
                _fmt.format_update(chunk)
            elif mode == "values":
                last_values = chunk

        _fmt.print_footer()
        return last_values or {"messages": []}

    async def _stream(
        self,
        query: str,
        max_iterations: int,
        thread: Optional[Thread] = None,
        display_process: bool = False,
    ) -> AsyncIterator[Dict[str, Any]]:
        """Stream agent execution in real-time with memory support.

        Args:
            query: User query to process
            max_iterations: Maximum agent loop iterations
            thread: Thread for conversation continuity
            display_process: Pretty-print intermediate steps while streaming

        Yields:
            Agent execution events (tool calls, responses, etc.)
        """
        await self._ensure_initialized()
        
        config = {"recursion_limit": max_iterations}
        thread_id = thread.thread_id if thread else None
        
        if thread_id and self.conversation_store:
            config["configurable"] = {"thread_id": thread_id}
        
        input_data = {"messages": [HumanMessage(content=query)]}

        if display_process:
            _fmt.print_header()

        final_result = None
        async for event in self.agent.astream(input_data, config=config):
            if display_process:
                _fmt.format_update(event)
            for node_name, data in event.items():
                if isinstance(data, dict) and "messages" in data:
                    final_result = data
            yield event

        if display_process:
            _fmt.print_footer()
        
        if final_result and thread_id:
            usage_metadata = self.token_manager.extract_usage(final_result)
            if usage_metadata:
                await self.token_manager.save_usage_stats(thread_id, usage_metadata)
    
    async def get_conversation_history(
        self, 
        thread: Thread
    ) -> List[Dict[str, Any]]:
        """Get conversation history for a specific thread.
        
        Args:
            thread: Thread to retrieve history for
            
        Returns:
            List of messages in the conversation
            
        Raises:
            ValueError: If agent is not initialized
        """
        
        state = await self.conversation_store.aget(thread.thread_id)
        if state and "messages" in state:
            return [msg.dict() if hasattr(msg, 'dict') else msg for msg in state["messages"]]
        return []
    
    async def clear_conversation(self, thread: Thread) -> bool:
        """Clear conversation history for a specific thread.
        
        Args:
            thread: Thread to clear
            
        Returns:
            True if cleared successfully, False otherwise
        """
        if not self._initialized:
            return False

        try:
            await self.conversation_store.adelete_thread(thread.thread_id)
            return True
        except Exception as exc:
            logger.error(f"Failed to clear conversation for thread {thread.thread_id}: {exc}")
            return False

    @staticmethod
    def _extract_response(result: Dict[str, Any]) -> str:
        """Extract the final text response from the agent result.

        Walks the message list backwards to find the last AIMessage with
        non-empty text content.  Handles the case where ``content`` is a
        list of content-blocks (e.g. Anthropic tool_use responses).
        """
        messages = result.get("messages", [])
        for msg in reversed(messages):
            if not isinstance(msg, AIMessage):
                continue
            content = msg.content
            if isinstance(content, str) and content.strip():
                return content
            if isinstance(content, list):
                text_parts = [
                    block.get("text", "") if isinstance(block, dict) else str(block)
                    for block in content
                    if not (isinstance(block, dict) and block.get("type") == "tool_use")
                ]
                joined = "".join(text_parts).strip()
                if joined:
                    return joined
        # Fallback: raw last message content
        if messages:
            fallback = messages[-1].content
            if isinstance(fallback, str):
                return fallback
            if isinstance(fallback, list):
                return "".join(
                    block.get("text", "") if isinstance(block, dict) else str(block)
                    for block in fallback
                )
        return ""