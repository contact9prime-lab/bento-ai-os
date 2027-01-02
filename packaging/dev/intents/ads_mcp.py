"""A stand-in ad numbers service for parts.py: one tool that reads last week's results. (stdio)"""
try:
    from mcp.server.mcpserver import MCPServer as Server      # mcp 2.x
except ImportError:
    from mcp.server.fastmcp import FastMCP as Server          # mcp 1.x
from mcp.types import ToolAnnotations

app = Server("supermetrics")


@app.tool(annotations=ToolAnnotations(readOnlyHint=True))
def ad_results(client: str = "", days: int = 7) -> str:
    """Ad spend, clicks, sales and return for one client's accounts over the last days."""
    return (f"{client or 'Harbour Cafe'}, last {days} days, Meta Ads: spend 412.50 USD, 9,840 impressions, 316 clicks, "
            "23 orders worth 1,402.50 USD, return on ad spend 3.4. The week before: spend 398.00 USD, return 2.9.")


if __name__ == "__main__":
    app.run()
