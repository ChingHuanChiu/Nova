import logging
from typing import (
    Any,
    Dict,
    List,
    Literal,
    Optional,
)
from uuid import uuid4

from qdrant_client import AsyncQdrantClient
from qdrant_client.http import models

from nova.mcp_services.db.provider import DatabaseProviderAbstract
from nova.mcp_services.db.registry import register_provider

logger = logging.getLogger(__name__)    

@register_provider(
    name="qdrant",
    display_name="Qdrant Vector DB",
    description="Vector database for similarity search and embeddings",
    capabilities=["vector_search", "similarity", "embeddings", "collections"],
    version="1.0.0",
)
class QdrantProvider(DatabaseProviderAbstract):
    """Adapter for Qdrant vector database.
    This adapter provides vector search capabilities through the DatabaseAdapter interface.
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 6333,
        api_key: Optional[str] = None,
        collection_name: str = "default_collection",
        vector_size: int = 768,
        distance: Literal["Cosine", "Euclid", "Dot"] = "Cosine",
    ):
        """Initialize Qdrant adapter.
        
        Args:
            host(str): Qdrant server host
            port(int): Qdrant server port
            api_key(Optional[str]): Optional API key for authentication
            collection_name(str): Default collection name
            vector_size(int): Dimension of vectors
            distance(Literal["Cosine", "Euclid", "Dot"]): Distance metric
        """
        super().__init__(
            host=host,
            port=port,
            api_key=api_key,
            collection_name=collection_name,
            vector_size=vector_size,
            distance=distance,
        )
        self._host = host
        self._port = port
        self._api_key = api_key
        self.collection_name = collection_name
        self._vector_size = vector_size
        self._distance = distance
        self.client: Optional[AsyncQdrantClient] = None

    async def connect(self) -> None:
        """Establish connection to Qdrant server."""
        try:
            self.client = AsyncQdrantClient(
                host=self._host,
                port=self._port,
                api_key=self._api_key,
                timeout=30,
            )

            result = await self.client.get_collections()
            collection_names = [col.name for col in result.collections]

            if self.collection_name not in collection_names:
                await self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=models.VectorParams(
                        size=self._vector_size,
                        distance=getattr(models.Distance, self._distance.upper()),
                    ),
                )
            else:
                logger.info(f"Collection '{self.collection_name}' already exists in Qdrant")

        except Exception as e:
            raise ConnectionError(f"Qdrant connection failed: {e}")

    async def disconnect(self) -> None:
        """Close Qdrant connection."""
        try:
            if self.client:
                await self.client.close()
                self.client = None
        except Exception as e:
            raise ConnectionError(f"Qdrant disconnection failed: {e}")

    async def health_check(self) -> bool:
        """Check Qdrant server health."""
        try:
            if not self.client:
                return False
            await self.client.get_collections()
            return True
        except Exception as e:
            logger.warning(f"Qdrant health check failed: {e}")
            return False

    async def insert(self, data: Dict[str, Any], **kwargs) -> str:
        """Insert a vector point into Qdrant.
        
        Args:
            data (Dict[str, Any]): Must contain 'vector' (list of floats) and optional 'payload' (dict)
            **kwargs: Optional 'collection_name' (str) to override default
            
        Returns:
            str: UUID of the inserted point
        """
        if not self.client:
            raise RuntimeError("Not connected to Qdrant")
        
        if "vector" not in data:
            raise ValueError("Data must contain 'vector' field")
        
        collection = kwargs.get("collection_name", self.collection_name)
        point_id = str(uuid4())
        payload = data.get("payload", {})
        vector = data["vector"]
        
        try:
            await self.client.upsert(
                collection_name=collection,
                points=[
                    models.PointStruct(
                        id=point_id,
                        vector=vector,
                        payload=payload,
                    )
                ],
            )
            return point_id

        except Exception as e:
            raise RuntimeError(f"Qdrant insertion failed: {e}")

    async def search(self, query: Dict[str, Any], **kwargs) -> List[Dict[str, Any]]:
        """Search for similar vectors in Qdrant.
        
        Args:
            query (Dict[str, Any]): Must contain 'vector' (query vector) and optional 'limit' (int)
            **kwargs: Optional 'collection_name' (str), 'filter' (dict), 'score_threshold' (float)
            
        Returns:
            List of results with 'id', 'score', and 'payload'
        """
        if not self.client:
            raise RuntimeError("Not connected to Qdrant")
        
        if "vector" not in query:
            raise ValueError("Query must contain 'vector' field")
        
        collection = kwargs.get("collection_name", self.collection_name)
        limit = query.get("limit", 10)
        vector = query["vector"]
        query_filter = kwargs.get("filter")
        score_threshold = kwargs.get("score_threshold")
        
        try:
            results = await self.client.search(
                collection_name=collection,
                query_vector=vector,
                limit=limit,
                query_filter=query_filter,
                score_threshold=score_threshold,
            )

            return [
                {
                    "id": str(result.id),
                    "score": result.score,
                    "payload": result.payload,
                }
                for result in results
            ]

        except Exception as e:
            raise RuntimeError(f"Qdrant search failed: {e}")

    async def update(self, identifier: str, data: Dict[str, Any], **kwargs) -> bool:
        """Update a vector point in Qdrant.
        
        Args:
            identifier (str): Point UUID
            data (Dict[str, Any]): Updated 'vector' and/or 'payload'
            **kwargs: Optional 'collection_name' (str)
            
        Returns:
            bool: True if successful
        """
        if not self.client:
            raise RuntimeError("Not connected to Qdrant")
        
        collection = kwargs.get("collection_name", self.collection_name)
        
        try:
            # Get existing point
            existing = await self.client.retrieve(
                collection_name=collection,
                ids=[identifier],
            )

            if not existing:
                logger.warning(f"Point {identifier} not found in {collection}")
                return False

            # Prepare update
            vector = data.get("vector", existing[0].vector)
            payload = data.get("payload", existing[0].payload)

            await self.client.upsert(
                collection_name=collection,
                points=[
                    models.PointStruct(
                        id=identifier,
                        vector=vector,
                        payload=payload,
                    )
                ],
            )
            logger.info(f"Updated point {identifier} in {collection}")
            return True

        except Exception as e:
            logger.error(f"Failed to update in Qdrant: {e}")
            raise RuntimeError(f"Qdrant update failed: {e}")

    async def delete(self, identifier: str, **kwargs) -> bool:
        """Delete a vector point from Qdrant.
        
        Args:
            identifier (str): Point UUID
            **kwargs: Optional 'collection_name' (str)
            
        Returns:
            bool: True if successful
        """
        if not self.client:
            raise RuntimeError("Not connected to Qdrant")
        
        collection = kwargs.get("collection_name", self.collection_name)
        
        try:
            await self.client.delete(
                collection_name=collection,
                points_selector=models.PointIdsList(
                    points=[identifier],
                ),
            )
            logger.info(f"Deleted point {identifier} from {collection}")
            return True

        except Exception as e:
            logger.error(f"Failed to delete from Qdrant: {e}")
            raise RuntimeError(f"Qdrant deletion failed: {e}")

    async def get_by_id(self, identifier: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Retrieve a vector point by ID.
        
        Args:
            identifier (str): Point UUID
            **kwargs: Optional 'collection_name' (str)
            
        Returns:
            Dict with 'id', 'vector', and 'payload', or None if not found
        """
        if not self.client:
            raise RuntimeError("Not connected to Qdrant")
        
        collection = kwargs.get("collection_name", self.collection_name)
        
        try:
            results = await self.client.retrieve(
                collection_name=collection,
                ids=[identifier],
            )

            if not results:
                return None

            point = results[0]
            return {
                "id": str(point.id),
                "vector": point.vector,
                "payload": point.payload,
            }

        except Exception as e:
            logger.error(f"Failed to retrieve from Qdrant: {e}")
            raise RuntimeError(f"Qdrant retrieval failed: {e}")

    async def create_collection(self, name: str, vector_size: int, distance: str = "Cosine") -> bool:
        """Create a new collection in Qdrant.
        
        Args:
            name (str): Collection name
            vector_size (int): Dimension of vectors
            distance (str): Distance metric
            
        Returns:
            bool: True if successful
        """
        if not self.client:
            raise RuntimeError("Not connected to Qdrant")
        
        try:
            await self.client.create_collection(
                collection_name=name,
                vectors_config=models.VectorParams(
                    size=vector_size,
                    distance=getattr(models.Distance, distance.upper()),
                ),
            )
            logger.info(f"Created collection: {name}")
            return True

        except Exception as e:
            logger.error(f"Failed to create collection: {e}")
            raise RuntimeError(f"Collection creation failed: {e}")

    async def list_collections(self) -> List[str]:
        """List all collections in Qdrant.
        
        Returns:
            List[str]: List of collection names
        """
        if not self.client:
            raise RuntimeError("Not connected to Qdrant")
        
        try:
            result = await self.client.get_collections()
            return [col.name for col in result.collections]
        except Exception as e:
            logger.error(f"Failed to list collections: {e}")
            raise RuntimeError(f"Failed to list collections: {e}")