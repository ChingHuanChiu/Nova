"""Pretty-print LangGraph agent events to the terminal."""

from __future__ import annotations
from typing import Any, Dict

from langchain_core.messages import AIMessage, ToolMessage


_GRAY = "\033[90m"
_YELLOW = "\033[33m"
_GREEN = "\033[32m"
_RED = "\033[31m"
_BOLD = "\033[1m"
_DIM = "\033[2m"
_RESET = "\033[0m"


class AgentEventFormatter:
    """Format and print LangGraph streaming events.
    """

    @staticmethod
    def print_header() -> None:
        print(f"\n  {_GRAY}{'─' * 48}{_RESET}")
        print(f"  {_BOLD}🔍 Process{_RESET}")
        print(f"  {_GRAY}{'─' * 48}{_RESET}")

    @staticmethod
    def print_footer() -> None:
        print(f"  {_GRAY}{'─' * 48}{_RESET}\n")

    @staticmethod
    def format_update(event: Dict[str, Any]) -> None:
        """Format and print a single LangGraph update event."""
        for node_name, data in event.items():
            if data is None:
                continue

            if "Middleware" in node_name:
                _format_middleware(node_name, data)
                continue

            if not isinstance(data, dict):
                continue

            for msg in data.get("messages", []):
                if isinstance(msg, AIMessage):
                    _format_ai_message(msg)
                elif isinstance(msg, ToolMessage):
                    _format_tool_message(msg)


def _format_middleware(node_name: str, data: Any) -> None:
    if not isinstance(data, dict):
        print(f"  {_GRAY}⚙️  {node_name}{_RESET}")
        return

    parts: list[str] = []

    skills_meta = data.get("skills_metadata")
    if skills_meta and isinstance(skills_meta, list):
        names = [s.get("name", "?") for s in skills_meta if isinstance(s, dict)]
        parts.append(f"skills=[{', '.join(names)}]")

    msgs = data.get("messages")
    if msgs is not None:
        inner = getattr(msgs, "value", msgs)
        if isinstance(inner, list):
            parts.append(f"messages({len(inner)})")

    shown_keys = {"skills_metadata", "messages"}
    for key in data:
        if key not in shown_keys:
            parts.append(f"{key}={data[key]}")

    detail = f"  → {', '.join(parts)}" if parts else ""
    print(f"  {_GRAY}⚙️  {node_name}{detail}{_RESET}")


def _format_ai_message(msg: AIMessage) -> None:
    if msg.tool_calls:
        for tc in msg.tool_calls:
            print(f"\n  {_YELLOW}🔧 Tool Call: {tc['name']}{_RESET}")
            for k, v in tc["args"].items():
                v_str = str(v)
                if len(v_str) > 300:
                    v_str = v_str[:300] + "…"
                print(f"     {_DIM}{k}: {v_str}{_RESET}")

    if hasattr(msg, "usage_metadata") and msg.usage_metadata:
        u = msg.usage_metadata
        inp = u.get("input_tokens", 0)
        out = u.get("output_tokens", 0)
        cache = u.get("input_token_details", {}).get("cache_read", 0)
        parts = [f"{inp:,} in", f"{out:,} out"]
        if cache:
            parts.append(f"{cache:,} cached")
        print(f"  {_GRAY}📊 {' / '.join(parts)}{_RESET}")


def _format_tool_message(msg: ToolMessage) -> None:
    content = str(msg.content)
    status = getattr(msg, "status", None)
    name = getattr(msg, "name", "unknown")

    if status == "error":
        print(f"\n  {_RED}❌ Error [{name}]:{_RESET}")
    else:
        print(f"\n  {_GREEN}✅ Result [{name}]:{_RESET}")

    lines = content.split("\n")
    for line in lines[:8]:
        if len(line) > 200:
            line = line[:200] + "…"
        print(f"     {_DIM}{line}{_RESET}")
    if len(lines) > 8:
        print(f"     {_DIM}… ({len(lines) - 8} more lines){_RESET}")