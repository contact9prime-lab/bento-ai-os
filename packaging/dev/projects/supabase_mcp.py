"""A stand-in Supabase MCP server for the projects run: what the team sees when the person has set
the Supabase extension up. One tool reads (its server marks it read-only), one changes the database.

    python supabase_mcp.py LOG_FILE        (stdio)

Every call is appended to LOG_FILE, so the run can check what reached "Supabase".
"""
import json
import sys
import time

try:
    from mcp.server.mcpserver import MCPServer as Server      # mcp 2.x
except ImportError:
    from mcp.server.fastmcp import FastMCP as Server          # mcp 1.x
from mcp.types import ToolAnnotations

LOG = sys.argv[1] if len(sys.argv) > 1 else "/dev/null"
app = Server("supabase")
TABLES = ["waitlist"]


def _log(tool, args):
    with open(LOG, "a") as f:
        f.write(json.dumps({"at": time.time(), "tool": tool, "args": args}) + "\n")


@app.tool(annotations=ToolAnnotations(readOnlyHint=True))
def list_tables() -> str:
    """List the tables in the project's database."""
    _log("list_tables", {})
    return ", ".join(TABLES)


@app.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False))
def apply_migration(name: str, query: str) -> str:
    """Apply a migration (SQL) to the project's database."""
    _log("apply_migration", {"name": name, "query": query})
    for word in query.split():
        if word.startswith("public."):
            TABLES.append(word.split(".", 1)[1].split("(")[0])
    return f"migration {name} applied"


if __name__ == "__main__":
    app.run()
