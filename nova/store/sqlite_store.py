import os
from typing import Any, Dict, List, Optional

import aiosqlite
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from nova.store.store import ReadableStore, ThreadStore


class SqliteStateStore(ReadableStore, ThreadStore):
    """SQLite-backed store for LangGraph checkpointed conversations.
    """

    def __init__(self, db_path: Optional[str] = None) -> None:
        self.db_path: str = db_path or os.path.join(os.getcwd(), ".nova", "memory.db")
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)

        self._conn: Optional[aiosqlite.Connection] = None
        self._checkpointer: Optional[AsyncSqliteSaver] = None
        self._initialized: bool = False

    async def initialize(self) -> None:
        if self._initialized:
            return

        self._conn = aiosqlite.connect(self.db_path)
        await self._conn.__aenter__()

        self._checkpointer = AsyncSqliteSaver(self._conn)
        await self._checkpointer.setup()

        self._initialized = True

    async def aclose(self) -> None:
        if self._conn is not None:
            try:
                await self._conn.close()
            except Exception as exc:
                raise RuntimeError(f"Error closing SQLite connection: {exc}")
            finally:
                self._conn = None
                self._checkpointer = None
                self._initialized = False

    def get_checkpointer(self) -> AsyncSqliteSaver:
        return self._ensure_ready()

    def get_connection(self) -> aiosqlite.Connection:
        return self._ensure_conn()

    async def aget(self, thread_id: str) -> Optional[Dict[str, Any]]:
        try:
            ckpt = self._ensure_ready()
            config = {"configurable": {"thread_id": thread_id}}
            tup = await ckpt.aget_tuple(config)
            if tup and tup.checkpoint:
                return tup.checkpoint.get("channel_values")
            return None
        except Exception as exc:
            raise RuntimeError(f"Failed to get checkpoint for thread {thread_id}: {exc}")

    async def adelete_thread(self, thread_id: str) -> None:
        try:
            ckpt = self._ensure_ready()
            await ckpt.adelete_thread(thread_id)
        except Exception as exc:
            raise RuntimeError(f"Failed to delete thread {thread_id}: {exc}")

    async def alist_threads(self) -> List[str]:
        conn = self._ensure_conn()
        async with conn.execute(
            "SELECT DISTINCT thread_id FROM checkpoints ORDER BY thread_id"
        ) as cur:
            return [row[0] async for row in cur]

    async def clear_all(self) -> None:
        conn = self._ensure_conn()
        await conn.execute("DELETE FROM writes")
        await conn.execute("DELETE FROM checkpoints")
        await conn.commit()

    def _ensure_conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError(
                "SqliteStore is not initialized. "
                "Call 'await store.initialize()' before use."
            )
        return self._conn

    def _ensure_ready(self) -> AsyncSqliteSaver:
        if self._checkpointer is None:
            raise RuntimeError(
                "SqliteStore is not initialized. "
                "Call 'await store.initialize()' before use."
            )
        return self._checkpointer
