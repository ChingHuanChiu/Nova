from typing import (
    Dict, 
    List, 
    Callable, 
    Optional, 
    Type
)
from pydantic import BaseModel
from langchain_core.tools import StructuredTool


class ToolRegistry:
    """Registry for tools.
    All tools are wrapped in StructuredTool for consistent interface.
    Use decorators to register functions or directly register StructuredTool instances.
    """
    
    def __init__(self):
        self._tools: Dict[str, StructuredTool] = {}
    
    def register(
        self,
        name: str,
        description: str,
        args_schema: Type[BaseModel],
        is_async: bool = True
    ):
        """Decorator to register a tool function.
        
        Args:
            name: Tool name (unique identifier)
            description: What the tool does
            args_schema: Pydantic model defining tool arguments
            is_async: Whether function is async (default: True)
            
        Example:
            tool_registry = ToolRegistry()
            @tool_registry.register(
                name="calculate",
                description="Perform arithmetic calculations",
                args_schema=CalculatorArgs
            )
            async def calculate(expression: str) -> str:
                return str(eval(expression))
        """
        def decorator(func: Callable) -> Callable:
            tool = StructuredTool(
                name=name,
                description=description,
                func=func if not is_async else None,
                coroutine=func if is_async else None,
                args_schema=args_schema
            )
            self._tools[name] = tool
            return func
        
        return decorator
    
    def register_tool(self, tool: StructuredTool) -> None:
        """Register an existing StructuredTool instance.
        
        Use this for dynamically loaded tools (MCP, skills, etc).
        
        Args:
            tool: StructuredTool instance to register
        """

        if not isinstance(tool, StructuredTool):
            raise ValueError("tool must be an instance of StructuredTool")
        
        self._tools[tool.name] = tool
    
    def register_batch(self, tools: List[StructuredTool]) -> None:
        """Register multiple tools at once.
        
        Args:
            tools: List of StructuredTool instances
        """
        for tool in tools:
            self.register_tool(tool)
    
    def get_tool(self, name: str) -> Optional[StructuredTool]:
        """Get a specific tool by name."""
        return self._tools.get(name)
    
    def get_all_tools(self) -> List[StructuredTool]:
        """Get all registered tools."""
        return list(self._tools.values())
    
    def get_tool_names(self) -> List[str]:
        """Get names of all registered tools."""
        return list(self._tools.keys())
    
    def unregister(self, name: str) -> bool:
        """Unregister a tool by name.
        
        Returns:
            True if tool was removed, False if not found
        """
        if name in self._tools:
            del self._tools[name]
            return True
        return False
    
    def clear(self) -> None:
        """Remove all registered tools."""
        count = len(self._tools)
        self._tools.clear()
    
    def __len__(self) -> int:
        return len(self._tools)
    
    def __contains__(self, name: str) -> bool:
        return name in self._tools
    
    def __repr__(self) -> str:
        return f"ToolRegistry({len(self._tools)} tools: {', '.join(self._tools.keys())})"
    

tool_registry = ToolRegistry()