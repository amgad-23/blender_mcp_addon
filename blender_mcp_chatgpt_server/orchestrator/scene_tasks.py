"""
scene_tasks.py
==============
Handles high-level Blender tasks like rendering, importing assets,
and tracking per-client session state via context_manager.
"""

import asyncio
import os
import tempfile
from relay_client import send_to_blender
from .context_manager import update_context, get_context


async def render_scene(client_id: str, output_name: str = "render.png"):
    """Trigger render in Blender, store output path, and remember it for this client."""
    tmp_dir = os.path.join(tempfile.gettempdir(), "mcp_blender_tmp")
    os.makedirs(tmp_dir, exist_ok=True)
    tmp_path = os.path.join(tmp_dir, output_name)

    code = f"""
import bpy, os
os.makedirs(os.path.dirname(r"{tmp_path}"), exist_ok=True)
bpy.context.scene.render.filepath = r"{tmp_path}"
bpy.ops.render.render(write_still=True)
"""

    try:
        result = send_to_blender(client_id, "execute_code", {"code": code})
        if result.get("status") != "ok":
            return {"status": "error", "message": result.get("message", "Unknown render error")}

        # Remember the render path
        update_context(client_id, "last_render", tmp_path)

        return {"status": "ok", "output": tmp_path, "message": "Render completed successfully."}

    except Exception as e:
        return {"status": "error", "message": f"Render failed: {e}"}


async def import_asset(client_id: str, asset_url: str):
    """Import remote GLB/FBX model into Blender and remember last import."""
    tmp_dir = os.path.join(tempfile.gettempdir(), "mcp_blender_tmp")
    os.makedirs(tmp_dir, exist_ok=True)
    local_path = os.path.join(tmp_dir, "mcp_import.glb")

    code = f"""
import bpy, urllib.request, os
os.makedirs(os.path.dirname(r"{local_path}"), exist_ok=True)
urllib.request.urlretrieve("{asset_url}", r"{local_path}")
bpy.ops.import_scene.gltf(filepath=r"{local_path}")
"""

    try:
        result = send_to_blender(client_id, "execute_code", {"code": code})
        if result.get("status") != "ok":
            return {"status": "error", "message": result.get("message", "Import failed")}

        update_context(client_id, "last_import", local_path)

        return {"status": "ok", "imported": local_path, "message": "Asset imported successfully."}

    except Exception as e:
        return {"status": "error", "message": f"Asset import failed: {e}"}


async def get_render_result(client_id: str):
    """Retrieve the last render path remembered for this client."""
    path = get_context(client_id, "last_render")
    if not path or not os.path.exists(path):
        return {"status": "error", "message": "No previous render found for this client."}

    return {"status": "ok", "path": path, "message": "Last render path retrieved."}


async def get_last_import(client_id: str):
    """Retrieve info about the last imported asset."""
    path = get_context(client_id, "last_import")
    if not path:
        return {"status": "error", "message": "No last import found."}
    return {"status": "ok", "path": path, "message": "Last imported asset path retrieved."}


if __name__ == "__main__":
    async def _test():
        cid = "demo-client"
        print(await render_scene(cid))
        print(await get_render_result(cid))
        print(await import_asset(cid, "https://example.com/model.glb"))
        print(await get_last_import(cid))

    asyncio.run(_test())
