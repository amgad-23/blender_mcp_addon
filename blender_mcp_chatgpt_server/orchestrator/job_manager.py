import asyncio, uuid

_jobs = {}

async def submit_job(coro):
    """Run a coroutine in background and register its status."""
    job_id = str(uuid.uuid4())
    _jobs[job_id] = {"status": "running"}
    try:
        result = await coro
        _jobs[job_id] = {"status": "done", "result": result}
    except Exception as e:
        _jobs[job_id] = {"status": "error", "error": str(e)}
    return job_id

def get_job_status(job_id):
    return _jobs.get(job_id, {"status": "unknown"})
