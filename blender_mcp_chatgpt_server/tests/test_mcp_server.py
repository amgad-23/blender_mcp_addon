import pytest
import asyncio
import json
from blender_mcp_chatgpt_server import blender_mcp_chatgpt


@pytest.mark.asyncio
async def test_list_clients_returns_json():
    """Ensure list_clients tool returns valid JSON structure."""
    ctx = None  # FastMCP Context not needed for this test
    result = await blender_mcp_chatgpt.list_clients(ctx)
    data = json.loads(result)
    assert "clients" in data
    assert isinstance(data["clients"], list)
    assert "count" in data


@pytest.mark.asyncio
async def test_render_status_returns_dict():
    """Ensure get_render_status returns dict with valid fields."""
    ctx = None
    fake_job = "fake123"
    result = blender_mcp_chatgpt.get_render_status(ctx, fake_job)
    data = json.loads(result)
    assert "status" in data
