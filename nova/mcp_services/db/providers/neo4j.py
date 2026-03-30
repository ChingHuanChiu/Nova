import re
from typing import (
    Any, 
    Dict, 
    List, 
    Optional
)

from neo4j import AsyncGraphDatabase, AsyncDriver
from neo4j.exceptions import Neo4jError

from nova.mcp_services.db.provider import DatabaseProviderAbstract
from nova.mcp_services.db.registry import register_provider


_CYPHER_IDENT_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')


def _safe_ident(value: str) -> str:
    """Validate a Cypher identifier (label / property name).

    Raises ``ValueError`` if the value contains characters that could
    lead to Cypher injection when interpolated into a query string.
    """
    if not _CYPHER_IDENT_RE.match(value):
        raise ValueError(
            f"Invalid Cypher identifier: {value!r}. "
            "Only alphanumeric characters and underscores are allowed."
        )
    return value


@register_provider(
    name="neo4j",
    display_name="Neo4j Graph DB",
    description="Graph database for connected data and relationships",
    capabilities=["graph", "cypher", "relationships", "transactions"],
    version="1.0.0",
)
class Neo4jProvider(DatabaseProviderAbstract):

    def __init__(
        self,
        uri: str,
        username: str = "neo4j",
        password: str = "password",
        database: str = "neo4j",
        max_connection_lifetime: int = 3600,
        max_connection_pool_size: int = 50,
    ):
        """Initialize Neo4j adapter.
        
        Args:
            uri(str): Neo4j connection URI
            username(str): Authentication username
            password(str): Authentication password
            database(str): Database name
            max_connection_lifetime(int): Maximum connection lifetime in seconds
            max_connection_pool_size(int): Maximum connection pool size
        """
        super().__init__(
            uri=uri,
            username=username,
            password=password,
            database=database,
            max_connection_lifetime=max_connection_lifetime,
            max_connection_pool_size=max_connection_pool_size,
        )
        self._uri = uri
        self._username = username
        self._password = password
        self.database = database
        self._max_connection_lifetime = max_connection_lifetime
        self._max_connection_pool_size = max_connection_pool_size
        self.driver: Optional[AsyncDriver] = None

    async def connect(self) -> None:
        """Establish connection to Neo4j server."""
        try:
            self.driver = AsyncGraphDatabase.driver(
                self._uri,
                auth=(self._username, self._password),
                max_connection_lifetime=self._max_connection_lifetime,
                max_connection_pool_size=self._max_connection_pool_size,
            )
            
            await self.driver.verify_connectivity()
            
        except Exception as e:
            raise ConnectionError(f"Neo4j connection failed: {e}")

    async def disconnect(self) -> None:
        """Close Neo4j connection."""
        try:
            if self.driver:
                await self.driver.close()
                self.driver = None
        except Exception as e:
            raise ConnectionError(f"Neo4j disconnection failed: {e}")

    async def health_check(self) -> bool:
        """Check Neo4j server health."""
        try:
            if not self.driver:
                return False
            
            async with self.driver.session(database=self.database) as session:
                result = await session.run("RETURN 1 AS health")
                record = await result.single()
                return record and record["health"] == 1
                
        except Exception as e:
            return False

    async def insert(self, data: Dict[str, Any], **kwargs) -> str:
        """Insert a node into Neo4j.
        
        Args:
            data (Dict[str, Any]): Must contain 'label' (node label) and 'properties' (dict)
            **kwargs: Optional 'return_property' (str) to specify which property to return as ID
            
        Returns:
            str: ID or specified property of the created node
        """
        if not self.driver:
            raise RuntimeError("Not connected to Neo4j")
        
        if "label" not in data or "properties" not in data:
            raise ValueError("Data must contain 'label' and 'properties' fields")
        
        label = _safe_ident(data["label"])
        properties = data["properties"]
        return_property = kwargs.get("return_property", "id")
        
        # Create Cypher query
        props_str = ", ".join([f"{_safe_ident(k)}: ${k}" for k in properties.keys()])
        _safe_ident(return_property)
        query = f"CREATE (n:{label} {{{props_str}}}) RETURN elementId(n) AS id, n.{return_property} AS prop"
        
        try:
            async with self.driver.session(database=self.database) as session:
                result = await session.run(query, **properties)
                record = await result.single()
                
                if record:
                    node_id = record.get("prop") or record.get("id")
                    return str(node_id)
                else:
                    raise RuntimeError("Failed to create node")
                    
        except Neo4jError as e:
            raise RuntimeError(f"Neo4j insertion failed: {e}")

    async def search(self, query: Dict[str, Any], **kwargs) -> List[Dict[str, Any]]:
        """Search for nodes in Neo4j.
        
        Args:
            query (Dict[str, Any]): Must contain 'label' (node label) and optional 'properties' (filter dict)
            **kwargs: Optional 'limit' (int), 'skip' (int)
            
        Returns:
            List of nodes with their properties
        """
        if not self.driver:
            raise RuntimeError("Not connected to Neo4j")
        
        if "label" not in query:
            raise ValueError("Query must contain 'label' field")
        
        label = _safe_ident(query["label"])
        properties = query.get("properties", {})
        limit = kwargs.get("limit", 100)
        skip = kwargs.get("skip", 0)
        
        # Build WHERE clause
        where_clauses = [f"n.{_safe_ident(k)} = ${k}" for k in properties.keys()]
        where_str = " AND ".join(where_clauses) if where_clauses else "true"
        
        cypher_query = f"""
        MATCH (n:{label})
        WHERE {where_str}
        RETURN elementId(n) AS id, properties(n) AS properties
        SKIP $skip
        LIMIT $limit
        """
        
        try:
            async with self.driver.session(database=self.database) as session:
                result = await session.run(
                    cypher_query,
                    **properties,
                    skip=skip,
                    limit=limit,
                )
                
                records = []
                async for record in result:
                    records.append({
                        "id": record["id"],
                        "properties": record["properties"],
                    })
                
                return records
                
        except Neo4jError as e:
            raise RuntimeError(f"Neo4j search failed: {e}")

    async def update(self, identifier: str, data: Dict[str, Any], **kwargs) -> bool:
        """Update a node in Neo4j.
        
        Args:
            identifier (str): Node element ID or unique property value
            data (Dict[str, Any]): Updated properties dict
            **kwargs: Optional 'label' (str), 'id_property' (str) (property name to use as identifier)
            
        Returns:
            bool: True if successful
        """
        if not self.driver:
            raise RuntimeError("Not connected to Neo4j")
        
        if not data:
            raise ValueError("Data cannot be empty")
        
        label = kwargs.get("label", "")
        id_property = kwargs.get("id_property", None)
        
        # Build query based on identifier type
        if id_property:
            _safe_ident(id_property)
            _safe_ident(label)
            match_clause = f"MATCH (n:{label} {{{id_property}: $identifier}})"
        else:
            match_clause = f"MATCH (n) WHERE elementId(n) = $identifier"
        
        set_clauses = [f"n.{_safe_ident(k)} = ${k}" for k in data.keys()]
        set_str = ", ".join(set_clauses)
        
        query = f"""
        {match_clause}
        SET {set_str}
        RETURN elementId(n) AS id
        """
        
        try:
            async with self.driver.session(database=self.database) as session:
                result = await session.run(query, identifier=identifier, **data)
                record = await result.single()
                
                if record:
                    return True
                else:
                    return False
                    
        except Neo4jError as e:
            raise RuntimeError(f"Neo4j update failed: {e}")

    async def delete(self, identifier: str, **kwargs) -> bool:
        """Delete a node from Neo4j.
        
        Args:
            identifier (str): Node element ID or unique property value
            **kwargs: Optional 'label' (str), 'id_property' (str), 'detach' (bool) (delete relationships)
            
        Returns:
            bool: True if successful
        """
        if not self.driver:
            raise RuntimeError("Not connected to Neo4j")
        
        label = kwargs.get("label", "")
        id_property = kwargs.get("id_property", None)
        detach = kwargs.get("detach", True)
        delete_clause = "DETACH DELETE" if detach else "DELETE"
        
        # Build query based on identifier type
        if id_property:
            _safe_ident(id_property)
            _safe_ident(label)
            match_clause = f"MATCH (n:{label} {{{id_property}: $identifier}})"
        else:
            match_clause = f"MATCH (n) WHERE elementId(n) = $identifier"
        
        query = f"""
        {match_clause}
        {delete_clause} n
        RETURN count(n) AS deleted_count
        """
        
        try:
            async with self.driver.session(database=self.database) as session:
                result = await session.run(query, identifier=identifier)
                record = await result.single()
                
                if record and record["deleted_count"] > 0:
                    return True
                else:
                    return False
                    
        except Neo4jError as e:
            raise RuntimeError(f"Neo4j deletion failed: {e}")

    async def get_by_id(self, identifier: str, **kwargs) -> Optional[Dict[str, Any]]:
        """Retrieve a node by its identifier.
        
        Args:
            identifier (str): Node element ID or unique property value
            **kwargs: Optional 'label' (str), 'id_property' (str)
            
        Returns:
            Dict with 'id' and 'properties', or None if not found
        """
        if not self.driver:
            raise RuntimeError("Not connected to Neo4j")
        
        label = kwargs.get("label", "")
        id_property = kwargs.get("id_property", None)
        
        # Build query based on identifier type
        if id_property:
            _safe_ident(id_property)
            _safe_ident(label)
            match_clause = f"MATCH (n:{label} {{{id_property}: $identifier}})"
        else:
            match_clause = f"MATCH (n) WHERE elementId(n) = $identifier"
        
        query = f"""
        {match_clause}
        RETURN elementId(n) AS id, properties(n) AS properties
        """
        
        try:
            async with self.driver.session(database=self.database) as session:
                result = await session.run(query, identifier=identifier)
                record = await result.single()
                
                if record:
                    return {
                        "id": record["id"],
                        "properties": record["properties"],
                    }
                else:
                    return None
                    
        except Neo4jError as e:
            raise RuntimeError(f"Neo4j retrieval failed: {e}")

    async def execute_cypher(self, query: str, parameters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Execute a custom Cypher query.
        
        Args:
            query (str): Cypher query string
            parameters (Optional[Dict[str, Any]]): Query parameters
            
        Returns:
            List of result records
        """
        if not self.driver:
            raise RuntimeError("Not connected to Neo4j")
        
        try:
            async with self.driver.session(database=self.database) as session:
                result = await session.run(query, **(parameters or {}))
                
                records = []
                async for record in result:
                    records.append(dict(record))
                
                return records
                
        except Neo4jError as e:
            raise RuntimeError(f"Cypher execution failed: {e}")

    async def create_relationship(
        self,
        from_id: str,
        to_id: str,
        relationship_type: str,
        properties: Optional[Dict[str, Any]] = None,
        **kwargs,
    ) -> str:
        """Create a relationship between two nodes.
        
        Args:
            from_id (str): Source node identifier
            to_id (str): Target node identifier
            relationship_type (str): Type of relationship
            properties (Optional[Dict[str, Any]]): Relationship properties
            **kwargs: Optional 'id_property' (str) for node matching
            
        Returns:
            str: Element ID of the created relationship
        """
        if not self.driver:
            raise RuntimeError("Not connected to Neo4j")
        
        id_property = kwargs.get("id_property", None)
        props = properties or {}
        
        if id_property:
            _safe_ident(id_property)
            match_clause = f"""
            MATCH (from), (to)
            WHERE from.{id_property} = $from_id AND to.{id_property} = $to_id
            """
        else:
            match_clause = f"""
            MATCH (from), (to)
            WHERE elementId(from) = $from_id AND elementId(to) = $to_id
            """
        
        _safe_ident(relationship_type)
        props_str = ", ".join([f"{_safe_ident(k)}: ${k}" for k in props.keys()])
        props_clause = f"{{{props_str}}}" if props_str else ""
        
        query = f"""
        {match_clause}
        CREATE (from)-[r:{relationship_type} {props_clause}]->(to)
        RETURN elementId(r) AS id
        """
        
        try:
            async with self.driver.session(database=self.database) as session:
                result = await session.run(query, from_id=from_id, to_id=to_id, **props)
                record = await result.single()
                
                if record:
                    rel_id = record["id"]
                    return rel_id
                else:
                    raise RuntimeError("Failed to create relationship")
                    
        except Neo4jError as e:
            raise RuntimeError(f"Relationship creation failed: {e}")