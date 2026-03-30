
def register_calculator_tools(mcp):
    """Register calculator tools with the MCP server.
    
    Args:
        mcp: FastMCP server instance
    """
    
    @mcp.tool()
    async def sum_calculator_mcp(a: float, b: float) -> float:
        """Calculate the sum of two numbers.
        
        Args:
            a: First number
            b: Second number
            
        Returns:
            float: The sum of a and b
        """
        result = a + b
        return result
