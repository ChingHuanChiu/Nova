from pydantic import (
    BaseModel, 
    Field,
    field_validator
)
from enum import Enum
from typing import (
    Any, 
    Dict, 
    List, 
    Optional
)


class DatabaseType(str, Enum):
    """Supported database types."""
    
    QDRANT = "qdrant"
    NEO4J = "neo4j"


class DistanceMetric(str, Enum):
    """Vector distance metrics for Qdrant."""
    
    COSINE = "Cosine"
    EUCLID = "Euclid"
    DOT = "Dot"


class HealthCheckResponse(BaseModel):
    """Health check response model."""
    
    database: DatabaseType
    healthy: bool
    message: Optional[str] = None


class OperationResponse(BaseModel):
    """Generic operation response model."""
    
    success: bool
    data: Optional[Dict[str, Any]] = None
    message: Optional[str] = None
    error: Optional[str] = None


class QdrantInsertRequest(BaseModel):
    """Request model for inserting a vector into Qdrant."""
    
    collection_name: Optional[str] = Field(None, description="Collection name (uses default if not provided)")
    vector: List[float] = Field(..., description="Vector embeddings", min_length=1)
    payload: Dict[str, Any] = Field(default_factory=dict, description="Metadata payload")
    
    @field_validator("vector")
    @classmethod
    def validate_vector(cls, v):
        """Validate vector is not empty and contains valid floats."""
        if not v:
            raise ValueError("Vector cannot be empty")
        if not all(isinstance(x, (int, float)) for x in v):
            raise ValueError("Vector must contain only numeric values")
        return v


class QdrantSearchRequest(BaseModel):
    """Request model for searching vectors in Qdrant."""
    
    collection_name: Optional[str] = Field(None, description="Collection name (uses default if not provided)")
    vector: List[float] = Field(..., description="Query vector", min_length=1)
    limit: int = Field(10, ge=1, le=1000, description="Maximum number of results")
    score_threshold: Optional[float] = Field(None, ge=0.0, le=1.0, description="Minimum score threshold")
    filter: Optional[Dict[str, Any]] = Field(None, description="Qdrant filter conditions")


class QdrantUpdateRequest(BaseModel):
    """Request model for updating a vector in Qdrant."""
    
    collection_name: Optional[str] = Field(None, description="Collection name (uses default if not provided)")
    point_id: str = Field(..., description="Point UUID to update")
    vector: Optional[List[float]] = Field(None, description="Updated vector")
    payload: Optional[Dict[str, Any]] = Field(None, description="Updated payload")
    
    @field_validator("point_id")
    @classmethod
    def validate_point_id(cls, v):
        """Validate point ID is not empty."""
        if not v or not v.strip():
            raise ValueError("Point ID cannot be empty")
        return v.strip()


class QdrantDeleteRequest(BaseModel):
    """Request model for deleting a vector from Qdrant."""
    
    collection_name: Optional[str] = Field(None, description="Collection name (uses default if not provided)")
    point_id: str = Field(..., description="Point UUID to delete")


class QdrantGetRequest(BaseModel):
    """Request model for retrieving a vector by ID from Qdrant."""
    
    collection_name: Optional[str] = Field(None, description="Collection name (uses default if not provided)")
    point_id: str = Field(..., description="Point UUID to retrieve")


class QdrantCreateCollectionRequest(BaseModel):
    """Request model for creating a new Qdrant collection."""
    
    name: str = Field(..., description="Collection name", min_length=1)
    vector_size: int = Field(..., ge=1, le=4096, description="Vector dimension")
    distance: DistanceMetric = Field(DistanceMetric.COSINE, description="Distance metric")


class Neo4jInsertRequest(BaseModel):
    """Request model for inserting a node into Neo4j."""
    
    label: str = Field(..., description="Node label", min_length=1)
    properties: Dict[str, Any] = Field(..., description="Node properties")
    return_property: Optional[str] = Field("id", description="Property to return as identifier")
    
    @field_validator("label")
    @classmethod
    def validate_label(cls, v):
        """Validate label format."""
        if not v or not v.strip():
            raise ValueError("Label cannot be empty")
        return v.strip()


class Neo4jSearchRequest(BaseModel):
    """Request model for searching nodes in Neo4j."""
    
    label: str = Field(..., description="Node label to search", min_length=1)
    properties: Dict[str, Any] = Field(default_factory=dict, description="Filter properties")
    limit: int = Field(100, ge=1, le=10000, description="Maximum number of results")
    skip: int = Field(0, ge=0, description="Number of results to skip")


class Neo4jUpdateRequest(BaseModel):
    """Request model for updating a node in Neo4j."""
    
    identifier: str = Field(..., description="Node identifier (element ID or property value)")
    properties: Dict[str, Any] = Field(..., description="Updated properties")
    label: Optional[str] = Field(None, description="Node label (for property-based lookup)")
    id_property: Optional[str] = Field(None, description="Property name to use as identifier")
    
    @field_validator("properties")
    @classmethod
    def validate_properties(cls, v):
        """Validate properties is not empty."""
        if not v:
            raise ValueError("Properties cannot be empty")
        return v


class Neo4jDeleteRequest(BaseModel):
    """Request model for deleting a node from Neo4j."""
    
    identifier: str = Field(..., description="Node identifier (element ID or property value)")
    label: Optional[str] = Field(None, description="Node label (for property-based lookup)")
    id_property: Optional[str] = Field(None, description="Property name to use as identifier")
    detach: bool = Field(True, description="Delete relationships before deleting node")


class Neo4jGetRequest(BaseModel):
    """Request model for retrieving a node by ID from Neo4j."""
    
    identifier: str = Field(..., description="Node identifier (element ID or property value)")
    label: Optional[str] = Field(None, description="Node label (for property-based lookup)")
    id_property: Optional[str] = Field(None, description="Property name to use as identifier")


class Neo4jCypherRequest(BaseModel):
    """Request model for executing a custom Cypher query."""
    
    query: str = Field(..., description="Cypher query string", min_length=1)
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Query parameters")
    
    @field_validator("query")
    @classmethod
    def validate_query(cls, v):
        """Validate query is not empty."""
        if not v or not v.strip():
            raise ValueError("Query cannot be empty")
        return v.strip()


class Neo4jRelationshipRequest(BaseModel):
    """Request model for creating a relationship between nodes."""
    
    from_id: str = Field(..., description="Source node identifier")
    to_id: str = Field(..., description="Target node identifier")
    relationship_type: str = Field(..., description="Relationship type", min_length=1)
    properties: Dict[str, Any] = Field(default_factory=dict, description="Relationship properties")
    id_property: Optional[str] = Field(None, description="Property name to use for node lookup")
    
    @field_validator("relationship_type")
    @classmethod
    def validate_relationship_type(cls, v):
        """Validate relationship type format."""
        if not v or not v.strip():
            raise ValueError("Relationship type cannot be empty")
        return v.strip().upper().replace(" ", "_")