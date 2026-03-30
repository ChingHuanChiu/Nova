import asyncio
import json
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Union

import httpx
from fastmcp import Client as FastMCPClient

from nova.common.exceptions import (
    MCPConnectionError,
    MCPProcessCrashError,
    MCPRequestError,
    MCPTimeoutError,
)
from nova.common.logger import get_logger
from nova.common.models import MCPClientConfig, MCPRequest, MCPResponse

logger = get_logger(__name__)


class MCPTransportBase(ABC):
    """Common interface for all MCP transports."""

    def __init__(self, config: MCPClientConfig) -> None:
        self.config = config

    @abstractmethod
    async def connect(self) -> None: ...

    @abstractmethod
    async def disconnect(self) -> None: ...

    @abstractmethod
    async def list_tools(self) -> List[Dict[str, Any]]: ...

    @abstractmethod
    async def call_tool(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Any: ...


class SSETransport(MCPTransportBase):
    """MCP transport over Server-Sent Events (HTTP).

    Delegates the MCP protocol to fastmcp.Client which correctly
    implements the SSE session handshake.
    """

    def __init__(self, config: MCPClientConfig) -> None:
        super().__init__(config)
        self._fastmcp_client: Optional[FastMCPClient] = None

    async def connect(self) -> None:
        if not self.config.sse_url:
            raise MCPConnectionError("SSE URL is required for SSE transport")

        # Health check before opening the SSE stream
        async with httpx.AsyncClient(
            headers=self.config.sse_headers or {},
            timeout=self.config.timeout,
        ) as tmp:
            try:
                response = await asyncio.wait_for(
                    tmp.get(f"{self.config.sse_url}/health"),
                    timeout=self.config.timeout,
                )
                response.raise_for_status()
            except asyncio.TimeoutError:
                raise MCPConnectionError(
                    f"Connection to SSE server timed out after {self.config.timeout}s"
                )
            except Exception as e:
                raise MCPConnectionError(f"Failed to connect to SSE server: {e}")

        self._fastmcp_client = FastMCPClient(self.config.sse_url)
        await self._fastmcp_client.__aenter__()

    async def disconnect(self) -> None:
        if self._fastmcp_client:
            await self._fastmcp_client.__aexit__(None, None, None)
            self._fastmcp_client = None

    async def list_tools(self) -> List[Dict[str, Any]]:
        tools = await self._fastmcp_client.list_tools()
        return [
            {
                "name": t.name,
                "description": t.description,
                "inputSchema": t.inputSchema,
            }
            for t in tools
        ]

    async def call_tool(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Any:
        result = await self._fastmcp_client.call_tool(name, arguments or {})
        return result.data


class STDIOTransport(MCPTransportBase):
    """MCP transport over STDIO (subprocess).

    Spawns the MCP server as a child process and communicates via
    JSON-RPC over stdin/stdout, following the MCP initialization handshake.
    """

    def __init__(self, config: MCPClientConfig) -> None:
        super().__init__(config)
        self._process: Optional[asyncio.subprocess.Process] = None
        self._reader_task: Optional[asyncio.Task] = None
        self._stderr_task: Optional[asyncio.Task] = None
        self._monitor_task: Optional[asyncio.Task] = None
        self._pending: Dict[Union[str, int], asyncio.Future] = {}
        self._request_id = 0

    def _next_id(self) -> int:
        self._request_id += 1
        return self._request_id

    async def connect(self) -> None:
        if not self.config.stdio_command:
            raise MCPConnectionError("STDIO command is required for STDIO transport")

        try:
            self._process = await asyncio.create_subprocess_exec(
                *self.config.stdio_command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.config.stdio_cwd,
                env=self.config.stdio_env,
            )
            self._reader_task = asyncio.create_task(self._reader())
            self._stderr_task = asyncio.create_task(self._stderr_reader())
            self._monitor_task = asyncio.create_task(self._monitor())
            await self._initialize()
        except MCPConnectionError:
            raise
        except Exception as e:
            raise MCPConnectionError(f"Failed to start STDIO process: {e}")

    async def _initialize(self) -> None:
        """MCP initialization handshake (required before any other request)."""
        await self._send(MCPRequest(
            id=self._next_id(),
            method="initialize",
            params={
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "nova", "version": "0.1.0"},
            },
        ))
        notif = json.dumps({
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
            "params": {},
        }) + "\n"
        self._process.stdin.write(notif.encode())
        await self._process.stdin.drain()

    async def disconnect(self) -> None:
        for future in self._pending.values():
            if not future.done():
                future.cancel()
        self._pending.clear()

        for task in (self._reader_task, self._stderr_task, self._monitor_task):
            if task:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        self._reader_task = self._stderr_task = self._monitor_task = None

        if self._process:
            self._process.terminate()
            try:
                await asyncio.wait_for(self._process.wait(), timeout=5.0)
            except asyncio.TimeoutError:
                self._process.kill()
                await self._process.wait()
            self._process = None

    async def list_tools(self) -> List[Dict[str, Any]]:
        response = await self._send(MCPRequest(id=self._next_id(), method="tools/list"))
        if response.error:
            raise MCPRequestError(
                f"Failed to list tools: {response.error}", {"error": response.error}
            )
        return response.result.get("tools", []) if response.result else []

    async def call_tool(self, name: str, arguments: Optional[Dict[str, Any]] = None) -> Any:
        response = await self._send(MCPRequest(
            id=self._next_id(),
            method="tools/call",
            params={"name": name, "arguments": arguments or {}},
        ))
        if response.error:
            raise MCPRequestError(
                f"Tool call failed: {response.error}",
                {"tool_name": name, "error": response.error},
            )
        return response.result

    async def _send(self, request: MCPRequest) -> MCPResponse:
        future: asyncio.Future = asyncio.Future()
        self._pending[request.id] = future
        try:
            self._process.stdin.write((request.model_dump_json() + "\n").encode())
            await asyncio.wait_for(self._process.stdin.drain(), timeout=self.config.timeout)
            return await asyncio.wait_for(future, timeout=self.config.timeout)
        except asyncio.TimeoutError:
            self._pending.pop(request.id, None)
            if not future.done():
                future.cancel()
            raise MCPTimeoutError(
                f"Request {request.id} timed out after {self.config.timeout}s",
                {"request_id": request.id},
            )
        except Exception as e:
            self._pending.pop(request.id, None)
            if not future.done():
                future.cancel()
            raise MCPRequestError(f"STDIO request failed: {e}", {"request_id": request.id})

    async def _reader(self) -> None:
        """Background task: read JSON-RPC responses from stdout."""
        while self._process and self._process.stdout:
            try:
                line = await asyncio.wait_for(
                    self._process.stdout.readline(),
                    timeout=self.config.timeout,
                )
                if not line:
                    break
                data = json.loads(line.decode().strip())
                response = MCPResponse(**data)
                if response.id in self._pending:
                    future = self._pending.pop(response.id)
                    if not future.done():
                        future.set_result(response)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break
            except Exception as e:
                raise MCPConnectionError(f"Error reading STDIO response: {e}")

    async def _stderr_reader(self) -> None:
        """Background task: drain stderr to prevent buffer blocking."""
        while self._process and self._process.stderr:
            try:
                line = await self._process.stderr.readline()
                if not line:
                    break
                msg = line.decode().strip()
                if msg:
                    logger.debug(f"[MCP stderr] {msg}")
            except asyncio.CancelledError:
                break
            except Exception as e:
                raise MCPConnectionError(f"Error reading STDIO stderr: {e}")

    async def _monitor(self) -> None:
        """Background task: detect process crash and fail pending requests."""
        try:
            returncode = await self._process.wait()
            error = MCPProcessCrashError(
                f"MCP Server process exited with code {returncode}",
                {"exit_code": returncode},
            )
            for future in self._pending.values():
                if not future.done():
                    future.set_exception(error)
            self._pending.clear()
        except asyncio.CancelledError:
            pass
        except Exception as e:
            raise MCPConnectionError(f"Error monitoring STDIO process: {e}")