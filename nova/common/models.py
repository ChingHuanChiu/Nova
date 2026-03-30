from typing import Any, Dict, List, Optional, Union
from datetime import datetime
from pydantic import BaseModel, Field

from nova.common.enums import MCPTransportMode


class Thread(BaseModel):
    """Represents a conversation thread."""

    thread_id: str = Field(description="Unique thread identifier")
    created_at: datetime = Field(default_factory=datetime.now, description="Thread creation timestamp")
    user_id: Optional[str] = Field(default=None, description="Optional user identifier")


class MCPRequest(BaseModel):
    """MCP protocol request."""
    
    jsonrpc: str = Field(default="2.0", description="JSON-RPC version")
    id: Union[str, int] = Field(description="Request identifier")
    method: str = Field(description="Method to call")
    params: Optional[Dict[str, Any]] = Field(default=None, description="Method parameters")


class MCPResponse(BaseModel):
    """MCP protocol response."""
    
    jsonrpc: str = Field(default="2.0", description="JSON-RPC version")
    id: Union[str, int] = Field(description="Request identifier")
    result: Optional[Any] = Field(default=None, description="Result data")
    error: Optional[Dict[str, Any]] = Field(default=None, description="Error information")


class MCPClientConfig(BaseModel):
    """Configuration for MCP client."""
    
    transport: MCPTransportMode = Field(default=MCPTransportMode.STDIO, description="Transport mode")
    
    # SSE transport settings
    sse_url: Optional[str] = Field(default=None, description="SSE server URL")
    sse_headers: Optional[Dict[str, str]] = Field(default=None, description="Additional HTTP headers")
    
    # STDIO transport settings
    stdio_command: Optional[List[str]] = Field(default=None, description="Command to start MCP server")
    stdio_cwd: Optional[str] = Field(default=None, description="Working directory for STDIO process")
    stdio_env: Optional[Dict[str, str]] = Field(default=None, description="Environment variables for STDIO")
    
    # Connection settings
    timeout: float = Field(default=30.0, description="Request timeout in seconds")
    max_retries: int = Field(default=3, description="Maximum number of retries")
