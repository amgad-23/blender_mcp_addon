import pytest
import asyncio
import os
from blender_mcp_chatgpt_server.orchestrator import scene_tasks

# Monkey-patch send_to_blender for testing (simulate successful Blender command)
scene_tasks.send_to_blender = lambda client_id, cmd, params=None: {"status": "ok", "result": "mocked-success"}


@pytest.mark.asyncio
async def test_render_scene_creates_context(tmp_path):
    """Ensure render_scene() creates temp path and updates context."""
    cid = "test-client"
    result = await scene_tasks.render_scene(cid)
    assert result["status"] == "ok"
    ctx = scene_tasks.get_context(cid, "last_render")
    assert ctx and "render.png" in ctx
    assert os.path.exists(os.path.dirname(ctx))


@pytest.mark.asyncio
async def test_import_asset_sets_last_import():
    """Ensure import_asset() updates last_import in context."""
    cid = "test-client"
    result = await scene_tasks.import_asset(cid, "https://example.com/fake_model.glb")
    assert result["status"] == "ok"
    ctx = scene_tasks.get_context(cid, "last_import")
    assert ctx.endswith(".glb")


@pytest.mark.asyncio
async def test_get_render_result_returns_path():
    """Ensure get_render_result() returns valid path."""
    cid = "test-client"
    await scene_tasks.render_scene(cid)
    result = await scene_tasks.get_render_result(cid)
    assert result["status"] == "ok"
    assert "render.png" in result["path"]


@pytest.mark.asyncio
async def test_get_last_import_returns_path():
    """Ensure get_last_import() retrieves stored import path."""
    cid = "test-client"
    await scene_tasks.import_asset(cid, "https://example.com/model.glb")
    result = await scene_tasks.get_last_import(cid)
    assert result["status"] == "ok"
    assert result["path"].endswith(".glb")
