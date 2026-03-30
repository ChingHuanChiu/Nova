from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class DatabaseProviderAbstract(ABC):
    """Abstract base class for database providers.
    
    This interface defines common operations for database interactions.
    Concrete implementations provide access to specific database systems.

    """

    def __init__(self, **kwargs):
        """Initialize the provider with configuration.
        
        Args:
            **kwargs: Configuration parameters for the provider
        """
        self.config = kwargs

    @abstractmethod
    async def connect(self) -> None:
        """Establish connection to the database.
        
        Raises:
            ConnectionError: If connection fails
        """
        raise NotImplementedError("connect method must be implemented by subclass")

    @abstractmethod
    async def disconnect(self) -> None:
        """Close the database connection.
        
        Raises:
            ConnectionError: If disconnection fails
        """
        raise NotImplementedError("disconnect method must be implemented by subclass")

    @abstractmethod
    async def health_check(self) -> bool:
        """Check if the database connection is healthy.
        
        Returns:
            bool: True if connection is healthy, False otherwise
        """
        raise NotImplementedError("health_check method must be implemented by subclass")

    @abstractmethod
    async def insert(self, data: Dict[str, Any], **kwargs) -> str:
        """Insert data into the database.
        
        Args:
            data: Data to insert
            **kwargs: Additional database-specific parameters
            
        Returns:
            str: Identifier of the inserted record
            
        Raises:
            ValueError: If data is invalid
            RuntimeError: If insertion fails
        """
        raise NotImplementedError("insert method must be implemented by subclass")

    @abstractmethod
    async def search(self, query: Dict[str, Any], **kwargs) -> List[Dict[str, Any]]:
        """Search for data in the database.
        
        Args:
            query: Search query parameters
            **kwargs: Additional database-specific parameters
            
        Returns:
            List[Dict[str, Any]]: List of matching records
            
        Raises:
            ValueError: If query is invalid
            RuntimeError: If search fails
        """
        raise NotImplementedError("search method must be implemented by subclass")

    @abstractmethod
    async def update(self, identifier: str, data: Dict[str, Any], **kwargs) -> bool:
        """Update existing data in the database.
        
        Args:
            identifier: Unique identifier of the record
            data: Updated data
            **kwargs: Additional database-specific parameters
            
        Returns:
            bool: True if update was successful
            
        Raises:
            ValueError: If data is invalid
            RuntimeError: If update fails
        """
        raise NotImplementedError("update method must be implemented by subclass")

    @abstractmethod
    async def delete(self, identifier: str, **kwargs) -> bool:
        """Delete data from the database.
        
        Args:
            identifier: Unique identifier of the record
            **kwargs: Additional database-specific parameters
            
        Returns:
            bool: True if deletion was successful
            
        Raises:
            ValueError: If identifier is invalid
            RuntimeError: If deletion fails
        """
        raise NotImplementedError("delete method must be implemented by subclass")

    @abstractmethod
    async def get_by_id(self, identifier: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Retrieve a single record by its identifier.
        
        Args:
            identifier: Unique identifier of the record
            **kwargs: Additional database-specific parameters
            
        Returns:
            Optional[Dict[str, Any]]: The record if found, None otherwise
            
        Raises:
            RuntimeError: If retrieval fails
        """
        raise NotImplementedError("get_by_id method must be implemented by subclass")