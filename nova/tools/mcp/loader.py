from typing import List

from langchain_core.tools import StructuredTool

from nova.common.exceptions import MCPToolLoadError
from nova.common.models import MCPClientConfig
from nova.common.logger import get_logger
from nova.tools.mcp.client import MCPClient
from nova.tools.mcp.tool import create_mcp_tool
from nova.tools.registry import tool_registry

logger = get_logger(__name__)


class MCPToolLoader:
    """Loader for MCP tools with lifecycle management.
    
    Manages multiple MCP server connections and converts MCP tools to 
    StructuredTool for use with LangChain DeepAgent. All tools are 
    registered to the global tool_registry.
    
    Example:
        # Single server
        loader = MCPToolLoader([config1])
        
        # Multiple servers
        loader = MCPToolLoader([config1, config2, config3])
        
        # Load and register tools to global registry
        await loader.load_and_register()
        
        # Get all tools from registry
        from nova.tools.registry import tool_registry
        tools = tool_registry.get_all_tools()
    """
    
    def __init__(self, configs: List[MCPClientConfig]) -> None:
        """Initialize MCP tool loader.
        
        Args:
            configs: List of MCP client configurations
        """
        self.configs = configs
        self.clients: List[MCPClient] = []
        self._loaded_tools: List[StructuredTool] = []
        self._loaded = False
        
        # Create clients for each config
        for config in configs:
            client = MCPClient(config)
            self.clients.append(client)
        
        logger.info(f"MCPToolLoader initialized with {len(self.clients)} server(s)")
    
    async def load_and_register(self) -> None:
        """Load tools from all MCP servers and register to global registry.
        
        Connects to all MCP servers, retrieves tool definitions, converts to
        StructuredTool, and registers to tool_registry.
        
        All tools are registered to the global tool_registry and can be
        retrieved via tool_registry.get_all_tools().
        
        Raises:
            MCPToolLoadError: If failed to load tools from any server
        """
        if self._loaded:
            logger.debug("Tools already loaded, skipping")
            return
        
        total_tools = 0
        failed_servers = 0
        
        for i, (config, client) in enumerate(zip(self.configs, self.clients)):
            try:
                await client.connect()
                
                raw_tools = await client.list_tools()
                logger.info(f"Server {i+1}/{len(self.clients)}: Discovered {len(raw_tools)} tools")
                
                for tool_def in raw_tools:
                    tool_name = tool_def.get("name", "unknown")
                    tool_desc = tool_def.get("description", "")
                    input_schema = tool_def.get("inputSchema")
                    
                    tool = create_mcp_tool(
                        client=client,
                        name=tool_name,
                        description=tool_desc,
                        input_schema=input_schema
                    )
                    
                    tool_registry.register_tool(tool)
                    self._loaded_tools.append(tool)
                    logger.debug(f"Registered MCP tool: {tool_name}: {tool_desc}")
                
                total_tools += len(raw_tools)
                
            except Exception as e:
                failed_servers += 1
                logger.error(f"Server {i+1}/{len(self.clients)} failed: {e}")
        
        self._loaded = True
    
    async def disconnect(self) -> None:
        """Disconnect from all MCP servers.
        
        Closes all client connections and cleans up resources.
        """
        for i, client in enumerate(self.clients):
            try:
                await client.disconnect()
            except Exception as e:
                logger.error(f"Error disconnecting from server {i+1}: {e}")
    
    def get_loaded_tools(self) -> List[StructuredTool]:
        """Get list of loaded tools without reloading.
        
        Returns:
            List of previously loaded tools, or empty list if not loaded
        """
        return self._loaded_tools.copy()
    
    def is_loaded(self) -> bool:
        """Check if tools have been loaded.
        
        Returns:
            True if tools have been loaded, False otherwise
        """
        return self._loaded
    
    def get_server_count(self) -> int:
        """Get the number of MCP servers configured.
        
        Returns:
            Number of MCP servers
        """
        return len(self.clients)