"""Helpers for DB provider access inside MCP tools."""

from __future__ import annotations

from typing import Dict, Optional

from nova.mcp_services.db.provider import DatabaseProviderAbstract
from nova.mcp_services.models.db import OperationResponse


def require_provider(
    providers: Dict[str, Optional[DatabaseProviderAbstract]],
    name: str,
) -> DatabaseProviderAbstract:
    """Return the named provider or raise ``ProviderNotReady``.

    Usage inside a DB tool function::

        provider = require_provider(providers, "qdrant")
        # ... use provider ...

    Raises:
        ProviderNotReady: If the provider is missing or not connected.
    """
    provider = providers.get(name)
    if provider is None:
        raise ProviderNotReady(name)
    return provider


class ProviderNotReady(Exception):
    """Raised when a requested database provider is not initialised."""

    def __init__(self, provider_name: str) -> None:
        self.provider_name = provider_name
        super().__init__(f"{provider_name} provider not initialized")

    def to_response(self) -> OperationResponse:
        return OperationResponse(
            success=False,
            error=f"{self.provider_name} provider not initialized",
        )
