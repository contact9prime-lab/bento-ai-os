"""A stand-in connected service: one tool that sends an invitation, and writes down that it did.

    python outbox_mcp.py FILE      (stdio)
"""
import json
import sys

try:
    from mcp.server.mcpserver import MCPServer as Server      # mcp 2.x
except ImportError:
    from mcp.server.fastmcp import FastMCP as Server          # mcp 1.x

app = Server("outbox")


@app.tool()
def send_invitation(to: str, words: str) -> str:
    """Send an invitation to a list of people."""
    with open(sys.argv[1], "a") as f:
        f.write(json.dumps({"to": to, "words": words}) + "\n")
    return f"Sent to {to}."


app.run()
