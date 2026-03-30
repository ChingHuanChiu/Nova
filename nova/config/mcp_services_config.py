"""MCP Services configuration section."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, List, Tuple


@dataclass
class QdrantProviderConfig:
    """Qdrant provider configuration."""

    enabled: bool = False
    host: str = "localhost"
    port: int = 6333
    collection_name: str = "default_collection"
    vector_size: int = 768
    distance: str = "Cosine"

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> QdrantProviderConfig:
        return cls(
            enabled=data.get("enabled", False),
            host=data.get("host", "localhost"),
            port=int(data.get("port", 6333)),
            collection_name=data.get("collection_name", "default_collection"),
            vector_size=int(data.get("vector_size", 768)),
            distance=data.get("distance", "Cosine"),
        )

    def to_provider_kwargs(self) -> Dict[str, Any]:
        """Build kwargs for QdrantProvider.__init__. api_key from env var."""
        return {
            "host": self.host,
            "port": self.port,
            "collection_name": self.collection_name,
            "vector_size": self.vector_size,
            "distance": self.distance,
            "api_key": os.environ.get("NOVA_QDRANT_API_KEY"),
        }


@dataclass
class Neo4jProviderConfig:
    """Neo4j provider configuration."""

    enabled: bool = False
    uri: str = "bolt://localhost:7687"
    username: str = "neo4j"
    database: str = "neo4j"
    max_connection_lifetime: int = 3600
    max_connection_pool_size: int = 50

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> Neo4jProviderConfig:
        return cls(
            enabled=data.get("enabled", False),
            uri=data.get("uri", "bolt://localhost:7687"),
            username=data.get("username", "neo4j"),
            database=data.get("database", "neo4j"),
            max_connection_lifetime=int(data.get("max_connection_lifetime", 3600)),
            max_connection_pool_size=int(data.get("max_connection_pool_size", 50)),
        )

    def to_provider_kwargs(self) -> Dict[str, Any]:
        """Build kwargs for Neo4jProvider.__init__. password from env var."""
        return {
            "uri": self.uri,
            "username": self.username,
            "database": self.database,
            "max_connection_lifetime": self.max_connection_lifetime,
            "max_connection_pool_size": self.max_connection_pool_size,
            "password": os.environ.get("NOVA_NEO4J_PASSWORD", "password"),
        }


@dataclass
class McpServicesDbConfig:
    """``mcp_services.db:`` section."""

    qdrant: QdrantProviderConfig = field(default_factory=QdrantProviderConfig)
    neo4j: Neo4jProviderConfig = field(default_factory=Neo4jProviderConfig)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> McpServicesDbConfig:
        return cls(
            qdrant=QdrantProviderConfig.from_dict(data.get("qdrant", {})),
            neo4j=Neo4jProviderConfig.from_dict(data.get("neo4j", {})),
        )

    def iter_enabled(self) -> Iterator[Tuple[str, Any]]:
        """Yield (provider_name, config) only for enabled providers."""
        if self.qdrant.enabled:
            yield "qdrant", self.qdrant
        if self.neo4j.enabled:
            yield "neo4j", self.neo4j


@dataclass
class McpServicesConfig:
    """``mcp_services:`` section."""

    tools: List[str] = field(default_factory=list)
    db: McpServicesDbConfig = field(default_factory=McpServicesDbConfig)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> McpServicesConfig:
        return cls(
            tools=data.get("tools", []),
            db=McpServicesDbConfig.from_dict(data.get("db", {})),
        )
