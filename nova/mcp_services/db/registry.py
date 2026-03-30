import logging
from typing import (
    Dict, 
    List, 
    Optional, 
    Type,
    TypeVar,
)
from pydantic import BaseModel, ConfigDict, Field

from nova.mcp_services.db.provider import DatabaseProviderAbstract

T = TypeVar('T', bound=DatabaseProviderAbstract)

logger = logging.getLogger(__name__)


class ProviderMetadata(BaseModel):
    """Metadata describing a database provider plugin."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    name: str = Field(description="Provider name (e.g., 'qdrant', 'neo4j')")
    display_name: str = Field(description="Human-readable name (e.g., 'Qdrant Vector DB')")
    description: str = Field(description="Brief description of the provider")
    provider_class: Type[DatabaseProviderAbstract] = Field(description="Provider class reference")
    capabilities: List[str] = Field(default_factory=list, description="Supported operations")
    version: str = Field(default="1.0.0", description="Provider version")


class ProviderRegistry:
    """Central registry for database provider plugins.
    """
    
    _instance: Optional["ProviderRegistry"] = None
    _providers: Dict[str, ProviderMetadata] = {}
    
    def __new__(cls) -> "ProviderRegistry":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    @classmethod
    def register(
        cls,
        name: str,
        provider_class: Type[DatabaseProviderAbstract],
        display_name: Optional[str] = None,
        description: Optional[str] = None,
        capabilities: Optional[List[str]] = None,
        version: str = "1.0.0",
    ) -> None:
        """Register a database provider plugin.
        
        Args:
            name(str): Unique provider identifier
            provider_class(Type[DatabaseProviderAbstract]): The provider class
            display_name(Optional[str]): Human-readable name
            description(Optional[str]): Provider description
            capabilities(Optional[List[str]]): List of supported operations
            version(str): Provider version
        """
        registry = cls()
        
        metadata = ProviderMetadata(
            name=name,
            display_name=display_name or name.title(),
            description=description or f"{name} database provider",
            provider_class=provider_class,
            capabilities=capabilities or [],
            version=version,
        )
        
        registry._providers[name] = metadata
    
    @classmethod
    def get(cls, name: str) -> Optional[ProviderMetadata]:
        """Get provider metadata by name.
        
        Args:
            name(str): Provider name
            
        Returns:
            ProviderMetadata or None if not found
        """
        registry = cls()
        return registry._providers.get(name)
    
    @classmethod
    def list_providers(cls) -> List[str]:
        """Get list of registered provider names.
        
        Returns:
            List of provider names
        """
        registry = cls()
        return list(registry._providers.keys())
    
    @classmethod
    def get_all_metadata(cls) -> Dict[str, ProviderMetadata]:
        """Get all registered provider metadata.
        
        Returns:
            Dictionary mapping provider names to metadata
        """
        registry = cls()
        return registry._providers.copy()
    
    @classmethod
    def unregister(cls, name: str) -> bool:
        """Unregister a provider.
        
        Args:
            name(str): Provider name to unregister
            
        Returns:
            True if unregistered, False if not found
        """
        registry = cls()
        if name in registry._providers:
            del registry._providers[name]
            return True
        return False
    
    @classmethod
    def clear(cls) -> None:
        """Clear all registered providers (primarily for testing)."""
        registry = cls()
        registry._providers.clear()
        logger.info("Cleared provider registry")


def register_provider(
    name: str,
    display_name: Optional[str] = None,
    description: Optional[str] = None,
    capabilities: Optional[List[str]] = None,
    version: str = "1.0.0",
):
    """Decorator for registering database provider classes.
    
    This decorator registers the provider class with the ProviderRegistry
    and returns the original class unchanged, preserving all metadata.
    
    Usage:
        @register_provider(
            name="postgresql",
            display_name="PostgreSQL",
            capabilities=["sql", "transactions", "relations"]
        )
        class PostgreSQLProvider(DatabaseProvider):
            ...
    
    Args:
        name(str): Unique provider identifier
        display_name(Optional[str]): Human-readable name
        description(Optional[str]): Provider description
        capabilities(Optional[List[str]]): List of supported operations
        version(str): Provider version
        
    Returns:
        The original class unchanged (with all metadata preserved)
    """
    def decorator(provider_class: T) -> T:
        """Register the provider and return the original class unchanged."""
        ProviderRegistry.register(
            name=name,
            provider_class=provider_class,
            display_name=display_name,
            description=description,
            capabilities=capabilities,
            version=version,
        )
        return provider_class
    
    return decorator