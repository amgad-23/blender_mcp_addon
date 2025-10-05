"""
mcp_server.py
=============
Main MCP server entrypoint for Blender MCP → ChatGPT integration.

Phase 3.2: Exposes high-level scene tools to ChatGPT, allowing
rendering, asset import, and context-aware actions.
"""

import os
import asyncio
import logging
from mcp.server.fastmcp import FastMCP, Context

from .scene_tasks import render_scene, import_asset, get_render_result, get_last_import
from .context_manager import get_context, update_context

# ---------------------------------------------------------------------
# Setup logging
# ---------------------------------------------------------------------
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("BlenderMCP-Server")

# ---------------------------------------------------------------------
# Server configuration
# ---------------------------------------------------------------------
MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("MCP_PORT", "8000"))

mcp = FastMCP("BlenderMCP-ChatGPT-Server")

# ---------------------------------------------------------------------
# Register tools
# ---------------------------------------------------------------------

@mcp.tool()
def ping(ctx: Context) -> str:
    """Simple health check for MCP server."""
    return "pong"


@mcp.tool()
async def render(ctx: Context, client_id: str, output_name: str = "render.png") -> dict:
    """Render current Blender scene."""
    result = await render_scene(client_id, output_name)
    return result


@mcp.tool()
async def import_model(ctx: Context, client_id: str, asset_url: str) -> dict:
    """Import a remote GLB/FBX asset into Blender."""
    result = await import_asset(client_id, asset_url)
    return result


@mcp.tool()
async def last_render(ctx: Context, client_id: str) -> dict:
    """Fetch last render result for this client."""
    return await get_render_result(client_id)


@mcp.tool()
async def last_import(ctx: Context, client_id: str) -> dict:
    """Fetch last imported asset for this client."""
    return await get_last_import(client_id)


@mcp.tool()
def context_get(ctx: Context, client_id: str, key: str) -> dict:
    """Generic get from context."""
    value = get_context(client_id, key)
    return {"status": "ok", "key": key, "value": value}


@mcp.tool()
def context_set(ctx: Context, client_id: str, key: str, value: str) -> dict:
    """Generic set in context."""
    update_context(client_id, key, value)
    return {"status": "ok", "message": f"Context key '{key}' updated."}


# ---------------------------------------------------------------------
# Run MCP server
# ---------------------------------------------------------------------

def main():
    logger.info(f"🚀 Starting Blender MCP ChatGPT Server on http://{MCP_HOST}:{MCP_PORT}/mcp")
    mcp.run(transport="streamable-http", host=MCP_HOST, port=MCP_PORT)


if __name__ == "__main__":
    main()
