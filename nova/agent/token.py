import time
from typing import Any, Dict, List, Optional, Protocol

import aiosqlite
from langchain_core.messages import AIMessage


class HasConnection(Protocol):
    """Structural protocol: anything with ``get_connection()``."""

    def get_connection(self) -> aiosqlite.Connection: ...


def extract_usage(result: Dict[str, Any]) -> Dict[str, int]:
    """Extract and aggregate token usage from one LangGraph invocation result.

    Returns an empty dict when no tokens were recorded.
    """
    total: Dict[str, int] = {
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
    }

    if "usage_metadata" in result:
        meta = result["usage_metadata"]
        total["input_tokens"] += meta.get("input_tokens", 0)
        total["output_tokens"] += meta.get("output_tokens", 0)

    for msg in result.get("messages", []):
        if isinstance(msg, AIMessage) and getattr(msg, "usage_metadata", None):
            meta = msg.usage_metadata
            total["input_tokens"] += meta.get("input_tokens", 0)
            total["output_tokens"] += meta.get("output_tokens", 0)

    total["total_tokens"] = total["input_tokens"] + total["output_tokens"]
    return total if total["total_tokens"] > 0 else {}


def format_usage_summary(stats: Dict[str, Any]) -> str:
    """Format a usage stats dict into a human-readable string."""
    input_tokens = stats.get("total_input_tokens", stats.get("input_tokens", 0))
    output_tokens = stats.get("total_output_tokens", stats.get("output_tokens", 0))

    lines: List[str] = [
        "Token Usage Summary",
        "=" * 50,
        f"Total Invocations: {stats.get('invocation_count', 0)}",
        f"Total Input Tokens: {input_tokens:,}",
        f"Total Output Tokens: {output_tokens:,}",
        f"Total Tokens: {stats.get('total_tokens', 0):,}",
        f"Active Threads: {len(stats.get('threads', []))}",
    ]

    invocations = stats.get("invocation_count", 0)
    if invocations > 0:
        avg = stats["total_tokens"] / invocations
        lines.append(f"Avg Tokens/Invocation: {avg:.1f}")

    return "\n".join(lines)


class TokenRepository:
    """Async SQLite CRUD for token usage statistics."""

    def __init__(self, store: HasConnection) -> None:
        self._store = store

    async def initialize(self) -> None:
        conn = self._store.get_connection()
        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS token_usage (
                thread_id TEXT NOT NULL,
                timestamp REAL NOT NULL,
                input_tokens INTEGER NOT NULL,
                output_tokens INTEGER NOT NULL,
                total_tokens INTEGER NOT NULL,
                PRIMARY KEY (thread_id, timestamp)
            )
            """
        )
        await conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_token_usage_thread
            ON token_usage(thread_id)
            """
        )
        await conn.commit()

    async def save(self, thread_id: str, usage: Dict[str, int]) -> None:
        if not usage:
            return
        conn = self._store.get_connection()
        await conn.execute(
            """
            INSERT INTO token_usage
            (thread_id, timestamp, input_tokens, output_tokens, total_tokens)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                thread_id,
                time.time(),
                usage.get("input_tokens", 0),
                usage.get("output_tokens", 0),
                usage.get("total_tokens", 0),
            ),
        )
        await conn.commit()

    async def get_by_thread(self, thread_id: str) -> Dict[str, Any]:
        conn = self._store.get_connection()
        async with conn.execute(
            """
            SELECT COUNT(*), SUM(input_tokens), SUM(output_tokens), SUM(total_tokens)
            FROM token_usage WHERE thread_id = ?
            """,
            (thread_id,),
        ) as cur:
            row = await cur.fetchone()
            if row and row[0] > 0:
                return {
                    "invocation_count": row[0],
                    "input_tokens": row[1] or 0,
                    "output_tokens": row[2] or 0,
                    "total_tokens": row[3] or 0,
                }
        return {"invocation_count": 0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0}

    async def get_total(self) -> Dict[str, Any]:
        conn = self._store.get_connection()
        async with conn.execute(
            "SELECT COUNT(*), SUM(input_tokens), SUM(output_tokens), SUM(total_tokens) FROM token_usage"
        ) as cur:
            row = await cur.fetchone()
            stats: Dict[str, Any] = {
                "invocation_count": row[0] if row else 0,
                "total_input_tokens": row[1] or 0,
                "total_output_tokens": row[2] or 0,
                "total_tokens": row[3] or 0,
            }
        async with conn.execute(
            "SELECT DISTINCT thread_id FROM token_usage ORDER BY thread_id"
        ) as cur:
            stats["threads"] = [r[0] async for r in cur]
        return stats

    async def clear(self, thread_id: Optional[str] = None) -> None:
        conn = self._store.get_connection()
        if thread_id:
            await conn.execute("DELETE FROM token_usage WHERE thread_id = ?", (thread_id,))
        else:
            await conn.execute("DELETE FROM token_usage")
        await conn.commit()


class TokenManager:
    """Convenience façade that composes extraction, persistence, and formatting.

    Keeps the existing public API so that ``NovaDeepAgent`` and ``NovaCLI``
    continue to work unchanged.
    """

    def __init__(self, store: HasConnection) -> None:
        self._repo = TokenRepository(store)

    async def initialize(self) -> None:
        await self._repo.initialize()

    async def save_usage_stats(self, thread_id: str, usage: Dict[str, int]) -> None:
        await self._repo.save(thread_id, usage)

    async def get_usage_stats(self, thread_id: str) -> Dict[str, Any]:
        return await self._repo.get_by_thread(thread_id)

    async def get_total_usage_stats(self) -> Dict[str, Any]:
        return await self._repo.get_total()

    async def clear_usage_stats(self, thread_id: Optional[str] = None) -> None:
        await self._repo.clear(thread_id)

    @staticmethod
    def extract_usage(result: Dict[str, Any]) -> Dict[str, int]:
        return extract_usage(result)

    async def get_usage_summary(self, thread_id: Optional[str] = None) -> str:
        stats = (
            await self._repo.get_by_thread(thread_id)
            if thread_id
            else await self._repo.get_total()
        )
        return format_usage_summary(stats)