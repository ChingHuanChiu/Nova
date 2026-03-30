"""Smoke tests for Nova MCP Server."""

import pytest
from fastmcp import Client
from nova.mcp_services.server import mcp


async def test_list_tools():
    """Print all registered tools with their descriptions."""
    async with Client(mcp) as client:
        tools = await client.list_tools()
        print("\n=== Registered Tools ===")
        for t in tools:
            print(f"  - {t.name}: {t.description}")
        print(f"Total: {len(tools)} tools")


async def test_tools_registered():
    """All expected tools should be listed."""
    async with Client(mcp) as client:
        tools = await client.list_tools()
        tool_names = {t.name for t in tools}
        assert "sum_calculator" in tool_names


async def test_sum_calculator_integers():
    async with Client(mcp) as client:
        result = await client.call_tool("sum_calculator", {"a": 3, "b": 4})
        assert result.data == 7.0


async def test_sum_calculator_floats():
    async with Client(mcp) as client:
        result = await client.call_tool("sum_calculator", {"a": -1.5, "b": 2.5})
        assert result.data == 1.0
