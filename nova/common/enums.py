from enum import Enum


class MCPTransportMode(str, Enum):
    """Supported transport modes for MCP communication."""
    
    SSE = "sse" 
    STDIO = "stdio"