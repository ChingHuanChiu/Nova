import asyncio
import os
import json
from typing import Dict, Any, List, Optional

from nova.store.store import FullStore, KnowledgeStore


class JsonMemoryStore(FullStore):
    """File-based store using JSON files."""

    def __init__(self, base_dir: Optional[str] = None) -> None:
        self.base_dir = base_dir or os.path.join(os.getcwd(), ".nova", "memory")
        os.makedirs(self.base_dir, exist_ok=True)

    def _get_thread_path(self, thread_id: str) -> str:
        safe_thread_id = "".join(c if c.isalnum() or c in "-_" else "_" for c in thread_id)
        return os.path.join(self.base_dir, f"{safe_thread_id}.json")

    def _get(self, thread_id: str) -> Optional[Dict[str, Any]]:
        file_path = self._get_thread_path(thread_id)
        if not os.path.exists(file_path):
            return None
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _put(self, thread_id: str, state: Dict[str, Any]) -> None:
        file_path = self._get_thread_path(thread_id)
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, default=str)

    def _delete_thread(self, thread_id: str) -> None:
        file_path = self._get_thread_path(thread_id)
        if os.path.exists(file_path):
            os.remove(file_path)

    def _list_threads(self) -> List[str]:
        threads = []
        if os.path.exists(self.base_dir):
            for filename in os.listdir(self.base_dir):
                if filename.endswith(".json"):
                    threads.append(filename[:-5])
        return threads

    async def aget(self, thread_id: str) -> Optional[Dict[str, Any]]:
        return await asyncio.to_thread(self._get, thread_id)

    async def aput(self, thread_id: str, state: Dict[str, Any]) -> None:
        await asyncio.to_thread(self._put, thread_id, state)

    async def adelete_thread(self, thread_id: str) -> None:
        await asyncio.to_thread(self._delete_thread, thread_id)

    async def alist_threads(self) -> List[str]:
        return await asyncio.to_thread(self._list_threads)


class MarkdownMemoryStore(FullStore, KnowledgeStore):
    """Markdown-based store for cross-session knowledge persistence."""

    def __init__(self, base_dir: Optional[str] = None) -> None:
        self.base_dir = base_dir or os.path.join(os.getcwd(), ".nova", "knowledge")
        os.makedirs(self.base_dir, exist_ok=True)

    def _get_file_path(self, thread_id: str) -> str:
        safe_key = "".join(c if c.isalnum() or c in "-_." else "_" for c in thread_id)
        if not safe_key.endswith(".md"):
            safe_key += ".md"
        return os.path.join(self.base_dir, safe_key)

    def _get(self, thread_id: str) -> Optional[Dict[str, Any]]:
        file_path = self._get_file_path(thread_id)
        if not os.path.exists(file_path):
            return None
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        return {"content": content}

    def _put(self, thread_id: str, state: Dict[str, Any]) -> None:
        file_path = self._get_file_path(thread_id)
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(state.get("content", ""))

    def _delete_thread(self, thread_id: str) -> None:
        file_path = self._get_file_path(thread_id)
        if os.path.exists(file_path):
            os.remove(file_path)

    def _list_threads(self) -> List[str]:
        threads = []
        for root, _, files in os.walk(self.base_dir):
            for filename in files:
                if filename.endswith(".md"):
                    rel = os.path.relpath(os.path.join(root, filename), self.base_dir)
                    threads.append(rel)
        return threads

    async def aget(self, thread_id: str) -> Optional[Dict[str, Any]]:
        return await asyncio.to_thread(self._get, thread_id)

    async def aput(self, thread_id: str, state: Dict[str, Any]) -> None:
        await asyncio.to_thread(self._put, thread_id, state)

    async def adelete_thread(self, thread_id: str) -> None:
        await asyncio.to_thread(self._delete_thread, thread_id)

    async def alist_threads(self) -> List[str]:
        return await asyncio.to_thread(self._list_threads)

    def get_file_paths(self, thread_ids: Optional[List[str]] = None) -> List[str]:
        targets = thread_ids or self._list_threads()
        paths = []
        for tid in targets:
            path = self._get_file_path(tid)
            if os.path.exists(path):
                paths.append(path)
        return paths
