"""Database providers package for MCP server."""

from nova.mcp_services.db.registry import ProviderRegistry, register_provider

# Import providers to trigger registration
from nova.mcp_services.db.providers.qdrant import QdrantProvider
from nova.mcp_services.db.providers.neo4j import Neo4jProvider

__all__ = [
    "ProviderRegistry",
    "register_provider",
    "QdrantProvider",
    "Neo4jProvider",
]