"""Neo4j-specific MCP tools."""

import logging
from typing import Dict, Optional

from nova.mcp_services.db.provider import DatabaseProviderAbstract
from nova.mcp_services.models.db import (
    Neo4jCypherRequest,
    Neo4jDeleteRequest,
    Neo4jGetRequest,
    Neo4jInsertRequest,
    Neo4jRelationshipRequest,
    Neo4jSearchRequest,
    Neo4jUpdateRequest,
    OperationResponse,
)
from nova.mcp_services.db.helpers import ProviderNotReady, require_provider

logger = logging.getLogger(__name__)

_PROVIDER = "neo4j"


def register_neo4j_tools(
    mcp,
    providers: Dict[str, Optional[DatabaseProviderAbstract]],
):
    """Register Neo4j tools with the MCP server."""

    @mcp.tool()
    async def neo4j_insert_node(request: Neo4jInsertRequest) -> OperationResponse:
        """Insert a node into Neo4j."""
        try:
            provider = require_provider(providers, _PROVIDER)
            node_id = await provider.insert(
                data={"label": request.label, "properties": request.properties},
                return_property=request.return_property,
            )
            return OperationResponse(
                success=True, data={"node_id": node_id},
                message=f"Successfully inserted node with ID: {node_id}",
            )
        except ProviderNotReady as exc:
            return exc.to_response()
        except Exception as e:
            logger.error(f"Error inserting node: {e}")
            return OperationResponse(success=False, error=str(e))

    @mcp.tool()
    async def neo4j_search_nodes(request: Neo4jSearchRequest) -> OperationResponse:
        """Search for nodes in Neo4j."""
        try:
            provider = require_provider(providers, _PROVIDER)
            results = await provider.search(
                query={"label": request.label, "properties": request.properties},
                limit=request.limit, skip=request.skip,
            )
            return OperationResponse(
                success=True,
                data={"results": results, "count": len(results)},
                message=f"Found {len(results)} nodes",
            )
        except ProviderNotReady as exc:
            return exc.to_response()
        except Exception as e:
            logger.error(f"Error searching nodes: {e}")
            return OperationResponse(success=False, error=str(e))

    @mcp.tool()
    async def neo4j_update_node(request: Neo4jUpdateRequest) -> OperationResponse:
        """Update an existing node in Neo4j."""
        try:
            provider = require_provider(providers, _PROVIDER)
            success = await provider.update(
                identifier=request.identifier, data=request.properties,
                label=request.label, id_property=request.id_property,
            )
            if success:
                return OperationResponse(
                    success=True,
                    message=f"Successfully updated node {request.identifier}",
                )
            return OperationResponse(
                success=False, error=f"Node {request.identifier} not found",
            )
        except ProviderNotReady as exc:
            return exc.to_response()
        except Exception as e:
            logger.error(f"Error updating node: {e}")
            return OperationResponse(success=False, error=str(e))

    @mcp.tool()
    async def neo4j_delete_node(request: Neo4jDeleteRequest) -> OperationResponse:
        """Delete a node from Neo4j."""
        try:
            provider = require_provider(providers, _PROVIDER)
            success = await provider.delete(
                identifier=request.identifier, label=request.label,
                id_property=request.id_property, detach=request.detach,
            )
            if success:
                return OperationResponse(
                    success=True,
                    message=f"Successfully deleted node {request.identifier}",
                )
            return OperationResponse(
                success=False, error=f"Node {request.identifier} not found",
            )
        except ProviderNotReady as exc:
            return exc.to_response()
        except Exception as e:
            logger.error(f"Error deleting node: {e}")
            return OperationResponse(success=False, error=str(e))

    @mcp.tool()
    async def neo4j_get_node(request: Neo4jGetRequest) -> OperationResponse:
        """Retrieve a node by ID from Neo4j."""
        try:
            provider = require_provider(providers, _PROVIDER)
            result = await provider.get_by_id(
                identifier=request.identifier, label=request.label,
                id_property=request.id_property,
            )
            if result:
                return OperationResponse(
                    success=True, data=result,
                    message=f"Successfully retrieved node {request.identifier}",
                )
            return OperationResponse(
                success=False, error=f"Node {request.identifier} not found",
            )
        except ProviderNotReady as exc:
            return exc.to_response()
        except Exception as e:
            logger.error(f"Error retrieving node: {e}")
            return OperationResponse(success=False, error=str(e))

    @mcp.tool()
    async def neo4j_execute_cypher(request: Neo4jCypherRequest) -> OperationResponse:
        """Execute a custom Cypher query in Neo4j."""
        try:
            provider = require_provider(providers, _PROVIDER)
            results = await provider.execute_cypher(
                query=request.query, parameters=request.parameters,
            )
            return OperationResponse(
                success=True,
                data={"results": results, "count": len(results)},
                message=f"Query executed successfully, returned {len(results)} records",
            )
        except ProviderNotReady as exc:
            return exc.to_response()
        except Exception as e:
            logger.error(f"Error executing Cypher query: {e}")
            return OperationResponse(success=False, error=str(e))

    @mcp.tool()
    async def neo4j_create_relationship(request: Neo4jRelationshipRequest) -> OperationResponse:
        """Create a relationship between two nodes in Neo4j."""
        try:
            provider = require_provider(providers, _PROVIDER)
            rel_id = await provider.create_relationship(
                from_id=request.from_id, to_id=request.to_id,
                relationship_type=request.relationship_type,
                properties=request.properties, id_property=request.id_property,
            )
            return OperationResponse(
                success=True, data={"relationship_id": rel_id},
                message=f"Successfully created relationship: {request.relationship_type}",
            )
        except ProviderNotReady as exc:
            return exc.to_response()
        except Exception as e:
            logger.error(f"Error creating relationship: {e}")
            return OperationResponse(success=False, error=str(e))