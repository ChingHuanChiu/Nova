"""SSE transport tests — requires a running server.

Start the server first:
    uv run python -m nova.mcp_services.server --transport sse

Then run:
    uv run pytest tests/test_mcp_services_sse.py -v -s
"""

import pytest
from fastmcp import Client

SSE_URL = "http://localhost:8000/sse"


async def test_sse_list_tools():
    """Print all registered tools via SSE."""
    async with Client(SSE_URL) as client:
        tools = await client.list_tools()
        print("\n=== Registered Tools (SSE) ===")
        for t in tools:
            print(f"  - {t.name}: {t.description}")
        print(f"Total: {len(tools)} tools")


async def test_sse_tools_registered():
    """Core tools should be present via SSE."""
    async with Client(SSE_URL) as client:
        tools = await client.list_tools()
        tool_names = {t.name for t in tools}
        assert "sum_calculator" in tool_names

async def test_sse_sum_calculator_integers():
    async with Client(SSE_URL) as client:
        result = await client.call_tool("sum_calculator", {"a": 3, "b": 4})
        assert result.data == 7.0


async def test_sse_sum_calculator_floats():
    async with Client(SSE_URL) as client:
        result = await client.call_tool("sum_calculator", {"a": -1.5, "b": 2.5})
        assert result.data == 1.0
