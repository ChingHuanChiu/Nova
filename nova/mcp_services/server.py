import argparse
import logging
from contextlib import asynccontextmanager
from typing import Callable, Dict, Optional

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

from nova.config import NovaConfig
from nova.mcp_services.db import ProviderRegistry
from nova.mcp_services.db.provider import DatabaseProviderAbstract
from nova.mcp_services.tools import (
    register_calculator_tools,
    register_neo4j_tools,
    register_qdrant_tools,
)

logger = logging.getLogger(__name__)

providers: Dict[str, Optional[DatabaseProviderAbstract]] = {}

_TOOL_REGISTRY: Dict[str, Callable] = {
    "calculator": register_calculator_tools,
}

_DB_TOOL_REGISTRY: Dict[str, Callable] = {
    "qdrant": lambda mcp: register_qdrant_tools(mcp, providers),
    "neo4j": lambda mcp: register_neo4j_tools(mcp, providers),
}


@asynccontextmanager
async def lifespan(app):
    """Lifespan context manager for server startup and shutdown."""
    global providers

    nova_config = NovaConfig()
    db_config = nova_config.mcp_services.db

    for provider_name, cfg in db_config.iter_enabled():
        metadata = ProviderRegistry.get(provider_name)
        if metadata is None:
            logger.warning(f"Provider '{provider_name}' enabled in config but not registered — skipping")
            continue
        try:
            provider = metadata.provider_class(**cfg.to_provider_kwargs())
            await provider.connect()
            providers[provider_name] = provider
        except Exception as e:
            logger.error(f"✗ Failed to connect to {provider_name}: {e}")
            providers[provider_name] = None

    yield

    for name, provider in providers.items():
        if provider:
            try:
                await provider.disconnect()
                logger.info(f"Closed {name}")
            except Exception as e:
                logger.error(f"Error closing {name}: {e}")
    providers.clear()


mcp = FastMCP("Nova MCP Server", lifespan=lifespan)

_nova_config = NovaConfig()
_enabled_tools = _nova_config.mcp_services.tools
for tool_name, register_fn in _TOOL_REGISTRY.items():
    if tool_name in _enabled_tools:
        register_fn(mcp)

_enabled_db = {name for name, _ in _nova_config.mcp_services.db.iter_enabled()}
for db_name, register_fn in _DB_TOOL_REGISTRY.items():
    if db_name in _enabled_db:
        register_fn(mcp)



@mcp.custom_route("/sse/health", methods=["GET"])
async def health(request: Request) -> JSONResponse:
    """Health check endpoint for SSE transport."""
    return JSONResponse({"status": "ok", "server": "Nova MCP Server"})


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Nova Database MCP Server - Supports Qdrant, Neo4j, and Calculator tools",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
                Transport Modes:
                stdio (default): Standard input/output transport for command-line tools
                sse:             Server-Sent Events transport for HTTP-based communication

                Examples:
                # Run with STDIO transport (default)
                python -m nova.mcp.server
                python -m nova.mcp.server --transport stdio
                
                # Run with SSE transport
                python -m nova.mcp.server --transport sse
                python -m nova.mcp.server --transport sse --host 0.0.0.0 --port 8000
                
                # With custom configuration
                NOVA_QDRANT_HOST=remote.qdrant.io python -m nova.mcp.server --transport sse
        """
    )
    
    parser.add_argument(
        "--transport",
        "-t",
        choices=["stdio", "sse"],
        default="stdio",
        help="Transport mode: stdio (default) or sse"
    )
    
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host for SSE transport (default: 127.0.0.1)"
    )
    
    parser.add_argument(
        "--port",
        "-p",
        type=int,
        default=8000,
        help="Port for SSE transport (default: 8000)"
    )
    
    parser.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Override log level from environment configuration"
    )
    
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_arguments()
        
    if args.transport == "stdio":
        # STDIO transport - for command-line tools and piped communication
        logger.info("Using STDIO transport (stdin/stdout)")
        mcp.run(transport="stdio")
    
    elif args.transport == "sse":
        # SSE transport - for HTTP-based communication
        logger.info(f"Using SSE transport on http://{args.host}:{args.port}")
        logger.info(f"SSE endpoint: http://{args.host}:{args.port}/sse")
        mcp.run(transport="sse", host=args.host, port=args.port)

    else:
        raise ValueError(f"Unsupported transport: {args.transport}")