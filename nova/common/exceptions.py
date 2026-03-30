
class NovaException(Exception):
    """Base exception for all Nova errors."""
    
    def __init__(self, message: str, details: dict = None):
        """Initialize exception.
        
        Args:
            message: Error message
            details: Additional error details
        """
        super().__init__(message)
        self.message = message
        self.details = details or {}
    
    def __str__(self) -> str:
        if self.details:
            return f"{self.message} | Details: {self.details}"
        return self.message


# MCP Client Exceptions
class MCPClientException(NovaException):
    """Base exception for MCP client errors."""
    pass


class MCPConnectionError(MCPClientException):
    """Raised when MCP client fails to connect."""
    pass


class MCPTimeoutError(MCPClientException):
    """Raised when MCP request times out."""
    pass


class MCPRequestError(MCPClientException):
    """Raised when MCP request fails."""
    pass


class MCPResponseError(MCPClientException):
    """Raised when MCP response is invalid or contains errors."""
    pass


class MCPProcessCrashError(MCPClientException):
    """Raised when MCP server process crashes unexpectedly."""
    pass


# MCP Tool Exceptions
class MCPToolException(NovaException):
    """Base exception for MCP tool errors."""
    pass


class MCPToolLoadError(MCPToolException):
    """Raised when tool loading fails."""
    pass


# Agent Exceptions
class AgentException(NovaException):
    """Base exception for agent errors."""
    pass


class SkillLoadError(AgentException):
    """Raised when skill loading fails."""
    pass
