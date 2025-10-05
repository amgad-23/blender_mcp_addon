import pytest
import asyncio
from blender_mcp_chatgpt_server.orchestrator.job_manager import submit_job, get_job_status


@pytest.mark.asyncio
async def test_submit_and_complete_job():
    """Ensure job_manager runs async coroutines and records completion."""

    async def dummy_job():
        await asyncio.sleep(0.1)
        return {"ok": True}

    job_id = await submit_job(dummy_job())
    await asyncio.sleep(0.3)  # wait for completion
    status = get_job_status(job_id)
    assert status["status"] == "done"
    assert status["result"]["ok"]


@pytest.mark.asyncio
async def test_job_status_for_invalid_id():
    """Ensure unknown job IDs are handled gracefully."""
    status = get_job_status("nonexistent")
    assert status["status"] == "unknown"
