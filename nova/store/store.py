from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class ReadableStore(ABC):
    """Async read-only store keyed by thread_id."""

    @abstractmethod
    async def aget(self, thread_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve state for *thread_id*, or ``None`` if missing."""

    async def initialize(self) -> None:  # noqa: B027 — optional hook
        """Optional async initialisation (DB schema, connections, etc.)."""

    async def aclose(self) -> None:  # noqa: B027
        """Optional async cleanup."""


class WritableStore(ABC):
    """Async write-only store keyed by thread_id."""

    @abstractmethod
    async def aput(self, thread_id: str, state: Dict[str, Any]) -> None:
        """Persist *state* under *thread_id*."""


class ThreadStore(ABC):
    """Thread lifecycle management."""

    @abstractmethod
    async def adelete_thread(self, thread_id: str) -> None:
        """Delete all data for *thread_id*."""

    @abstractmethod
    async def alist_threads(self) -> List[str]:
        """List all known thread IDs."""


class KnowledgeStore(ABC):
    """Store that can expose its backing file paths (for DeepAgent memory)."""

    @abstractmethod
    def get_file_paths(self, thread_ids: Optional[List[str]] = None) -> List[str]:
        """Return absolute file paths for the given (or all) entries."""

class ReadWriteStore(ReadableStore, WritableStore, ABC):
    """Readable + Writable (e.g. MarkdownMemoryStore)."""


class FullStore(ReadableStore, WritableStore, ThreadStore, ABC):
    """Read + Write + Thread management (e.g. JsonMemoryStore)."""