import logging
from typing import Dict, Optional

from nova.mcp_services.db.provider import DatabaseProviderAbstract
from nova.mcp_services.models.db import (
    OperationResponse,
    QdrantCreateCollectionRequest,
    QdrantDeleteRequest,
    QdrantGetRequest,
    QdrantInsertRequest,
    QdrantSearchRequest,
    QdrantUpdateRequest,
)
from nova.mcp_services.db.helpers import ProviderNotReady, require_provider

logger = logging.getLogger(__name__)

_PROVIDER = "qdrant"


def register_qdrant_tools(
    mcp,
    providers: Dict[str, Optional[DatabaseProviderAbstract]],
):
    """Register Qdrant tools with the MCP server.
    
    Args:
        mcp: FastMCP server instance
        providers: Dictionary of provider instances
    """
    
    @mcp.tool()
    async def qdrant_insert_vector(request: QdrantInsertRequest) -> OperationResponse:
        """Insert a vector with payload into Qdrant.
        
        Args:
            request: Insert request with vector and payload
            
        Returns:
            OperationResponse: Operation result with point ID
        """
        try:
            provider = require_provider(providers, _PROVIDER)
            point_id = await provider.insert(
                data={"vector": request.vector, "payload": request.payload},
                collection_name=request.collection_name,
            )
            return OperationResponse(
                success=True,
                data={"point_id": point_id},
                message=f"Successfully inserted vector with ID: {point_id}",
            )
        except ProviderNotReady as exc:
            return exc.to_response()
        except Exception as e:
            logger.error(f"Error inserting vector: {e}")
            return OperationResponse(
                success=False,
                error=str(e),
            )
    
    @mcp.tool()
    async def qdrant_search_vectors(request: QdrantSearchRequest) -> OperationResponse:
        """Search for similar vectors in Qdrant.
        
        Args:
            request: Search request with query vector and parameters
            
        Returns:
            OperationResponse: Search results with scores
        """
        try:
            provider = require_provider(providers, _PROVIDER)
            results = await provider.search(
                query={"vector": request.vector, "limit": request.limit},
                collection_name=request.collection_name,
                filter=request.filter,
                score_threshold=request.score_threshold,
            )
            return OperationResponse(
                success=True,
                data={"results": results, "count": len(results)},
                message=f"Found {len(results)} similar vectors",
            )
        except ProviderNotReady as exc:
            return exc.to_response()
        except Exception as e:
            logger.error(f"Error searching vectors: {e}")
            return OperationResponse(
                success=False,
                error=str(e),
            )
    
    @mcp.tool()
    async def qdrant_update_vector(request: QdrantUpdateRequest) -> OperationResponse:
        """Update an existing vector in Qdrant.
        
        Args:
            request: Update request with point ID and new data
            
        Returns:
            OperationResponse: Operation result
        """
        try:
            provider = require_provider(providers, _PROVIDER)
            data = {}
            if request.vector:
                data["vector"] = request.vector
            if request.payload is not None:
                data["payload"] = request.payload

            success = await provider.update(
                identifier=request.point_id,
                data=data,
                collection_name=request.collection_name,
            )

            if success:
                return OperationResponse(
                    success=True,
                    message=f"Successfully updated vector {request.point_id}",
                )
            else:
                return OperationResponse(
                    success=False,
                    error=f"Vector {request.point_id} not found",
                )
        except ProviderNotReady as exc:
            return exc.to_response()
        except Exception as e:
            logger.error(f"Error updating vector: {e}")
            return OperationResponse(
                success=False,
                error=str(e),
            )
    
    @mcp.tool()
    async def qdrant_delete_vector(request: QdrantDeleteRequest) -> OperationResponse:
        """Delete a vector from Qdrant.
        
        Args:
            request: Delete request with point ID
            
        Returns:
            OperationResponse: Operation result
        """
        try:
            provider = require_provider(providers, _PROVIDER)
            success = await provider.delete(
                identifier=request.point_id,
                collection_name=request.collection_name,
            )

            if success:
                return OperationResponse(
                    success=True,
                    message=f"Successfully deleted vector {request.point_id}",
                )
            else:
                return OperationResponse(
                    success=False,
                    error=f"Vector {request.point_id} not found",
                )
        except ProviderNotReady as exc:
            return exc.to_response()
        except Exception as e:
            logger.error(f"Error deleting vector: {e}")
            return OperationResponse(
                success=False,
                error=str(e),
            )
    
    @mcp.tool()
    async def qdrant_get_vector(request: QdrantGetRequest) -> OperationResponse:
        """Retrieve a vector by ID from Qdrant.
        
        Args:
            request: Get request with point ID
            
        Returns:
            OperationResponse: Vector data if found
        """
        try:
            provider = require_provider(providers, _PROVIDER)
            result = await provider.get_by_id(
                identifier=request.point_id,
                collection_name=request.collection_name,
            )

            if result:
                return OperationResponse(
                    success=True,
                    data=result,
                    message=f"Successfully retrieved vector {request.point_id}",
                )
            else:
                return OperationResponse(
                    success=False,
                    error=f"Vector {request.point_id} not found",
                )
        except ProviderNotReady as exc:
            return exc.to_response()
        except Exception as e:
            logger.error(f"Error retrieving vector: {e}")
            return OperationResponse(
                success=False,
                error=str(e),
            )
    
    @mcp.tool()
    async def qdrant_create_collection(request: QdrantCreateCollectionRequest) -> OperationResponse:
        """Create a new collection in Qdrant.
        
        Args:
            request: Collection creation request
            
        Returns:
            OperationResponse: Operation result
        """
        try:
            provider = require_provider(providers, _PROVIDER)
            success = await provider.create_collection(
                name=request.name,
                vector_size=request.vector_size,
                distance=request.distance.value,
            )

            if success:
                return OperationResponse(
                    success=True,
                    message=f"Successfully created collection {request.name}",
                )
            else:
                return OperationResponse(
                    success=False,
                    error=f"Failed to create collection {request.name}",
                )
        except ProviderNotReady as exc:
            return exc.to_response()
        except Exception as e:
            logger.error(f"Error creating collection: {e}")
            return OperationResponse(
                success=False,
                error=str(e),
            )
    
    @mcp.tool()
    async def qdrant_list_collections() -> OperationResponse:
        """List all collections in Qdrant.
        
        Returns:
            OperationResponse: List of collection names
        """
        try:
            provider = require_provider(providers, _PROVIDER)
            collections = await provider.list_collections()
            return OperationResponse(
                success=True,
                data={"collections": collections, "count": len(collections)},
                message=f"Found {len(collections)} collections",
            )
        except ProviderNotReady as exc:
            return exc.to_response()
        except Exception as e:
            logger.error(f"Error listing collections: {e}")
            return OperationResponse(
                success=False,
                error=str(e),
            )