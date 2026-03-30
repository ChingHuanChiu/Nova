from typing import Dict, Any, Optional
from pydantic import create_model, Field
from langchain_core.tools import StructuredTool

from nova.tools.mcp.client import MCPClient
from nova.common.logger import get_logger

logger = get_logger(__name__)


def create_mcp_tool(
    client: MCPClient,
    name: str,
    description: str,
    input_schema: Optional[Dict[str, Any]] = None
) -> StructuredTool:
    """Create StructuredTool from MCP tool definition.
    
    Wraps MCP tool execution in LangChain StructuredTool interface for
    compatibility with DeepAgent.
    
    Args:
        client: MCP client for tool execution
        name: Tool name
        description: Tool description
        input_schema: JSON schema for tool inputs
        
    Returns:
        StructuredTool wrapping the MCP tool
    """
   
    if input_schema and input_schema.get("type") == "object":
        properties = input_schema.get("properties", {})
        required = input_schema.get("required", [])
        
        # Build Pydantic fields from JSON schema
        fields = {}
        for param_name, param_schema in properties.items():
            param_type = _json_type_to_python_type(param_schema.get("type", "string"))
            param_desc = param_schema.get("description", f"{param_name} parameter")
            is_required = param_name in required
            
            if is_required:
                fields[param_name] = (param_type, Field(description=param_desc))
            else:
                fields[param_name] = (
                    Optional[param_type], 
                    Field(default=None, description=param_desc)
                )
        
        # Create Pydantic model for argument validation
        args_schema = create_model(f"{name}Args", **fields)
    else:
        # No arguments
        args_schema = create_model(f"{name}Args")
    
    async def execute_mcp_tool(**kwargs) -> str:
        """Execute MCP tool via client.
        
        Args:
            **kwargs: Tool arguments from LangChain
            
        Returns:
            Tool execution result as string
            
        Raises:
            Exception: If tool execution fails
        """
        try:
            
            result = await client.call_tool(tool_name=name, arguments=kwargs)
            return str(result)
        except Exception as e:
            logger.error(f"MCP tool {name} failed: {e}")
            raise
    
    return StructuredTool(
        name=name,
        description=description,
        func=execute_mcp_tool,
        coroutine=execute_mcp_tool,
        args_schema=args_schema
    )


def _json_type_to_python_type(json_type: str) -> type:
    """Convert JSON schema type to Python type.
    
    Args:
        json_type: JSON schema type string
        
    Returns:
        Corresponding Python type
    """
    type_mapping = {
        "string": str,
        "number": float,
        "integer": int,
        "boolean": bool,
        "array": list,
        "object": dict,
    }
    return type_mapping.get(json_type, str)