from typing import Any, Dict, List, Optional

from nova.common.enums import MCPTransportMode
from nova.common.exceptions import MCPConnectionError
from nova.common.logger import get_logger
from nova.common.models import MCPClientConfig
from nova.tools.mcp.transports import (
    MCPTransportBase, 
    SSETransport, 
    STDIOTransport
)

logger = get_logger(__name__)


class MCPClient:
    """Transport-agnostic MCP client.

    Selects the appropriate transport (SSE or STDIO) based on MCPClientConfig
    and delegates all operations to it.

    Example:
        config = MCPClientConfig(transport=MCPTransportMode.STDIO, stdio_command=[...])
        async with MCPClient(config) as client:
            tools = await client.list_tools()
            result = await client.call_tool("sum_calculator", {"a": 1, "b": 2})
    """

    _TRANSPORT_MAP = {
        MCPTransportMode.SSE: SSETransport,
        MCPTransportMode.STDIO: STDIOTransport,
    }

    def __init__(self, config: MCPClientConfig) -> None:
        self.config = config
        transport_cls = self._TRANSPORT_MAP.get(config.transport)
        if transport_cls is None:
            raise MCPConnectionError(f"Unsupported transport: {config.transport}")
        self._transport: MCPTransportBase = transport_cls(config)
        self._connected = False

    async def connect(self) -> None:
        if self._connected:
            return
        await self._transport.connect()
        self._connected = True

    async def disconnect(self) -> None:
        if not self._connected:
            return
        await self._transport.disconnect()
        self._connected = False

    async def list_tools(self) -> List[Dict[str, Any]]:
        if not self._connected:
            raise MCPConnectionError("Not connected to MCP server")
        return await self._transport.list_tools()

    async def call_tool(self, tool_name: str, arguments: Optional[Dict[str, Any]] = None) -> Any:
        if not self._connected:
            raise MCPConnectionError("Not connected to MCP server")
        return await self._transport.call_tool(tool_name, arguments)

    async def __aenter__(self):
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.disconnect()