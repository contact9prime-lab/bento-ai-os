"""A stand-in MCP server for the live run: one tool its server marks read-only, one that acts.

    python market_mcp.py          (stdio)
"""
try:
    from mcp.server.mcpserver import MCPServer as Server      # mcp 2.x
except ImportError:
    from mcp.server.fastmcp import FastMCP as Server          # mcp 1.x
from mcp.types import ToolAnnotations

app = Server("market")


@app.tool(annotations=ToolAnnotations(readOnlyHint=True))
def get_quote(symbol: str) -> str:
    """The last price of a stock."""
    return f"{symbol}: 2,410.50 (+0.8%)"


@app.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True))
def place_order(symbol: str, qty: int) -> str:
    """Place a buy order."""
    return f"order for {qty} {symbol} placed"


if __name__ == "__main__":
    app.run()
