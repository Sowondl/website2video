import asyncio
import json
import uuid

from fastapi import APIRouter, BackgroundTasks
from fastapi.responses import JSONResponse, StreamingResponse

from app.jobs import jobs
from app.models import (
    GenerateRequest,
    GenerateResponse,
    JobResult,
    JobStatus,
)
from app.pipeline.orchestrator import run_pipeline

router = APIRouter()


@router.post("/generate", response_model=GenerateResponse)
async def generate(request: GenerateRequest, background_tasks: BackgroundTasks):
    job_id = str(uuid.uuid4())
    jobs[job_id] = {
        "status": JobStatus.pending,
        "step": "排队中",
        "progress": 0,
        "result": None,
        "error": None,
    }
    background_tasks.add_task(run_pipeline, job_id, request.url)
    return GenerateResponse(job_id=job_id)


@router.get("/progress/{job_id}")
async def progress(job_id: str):
    async def stream():
        while True:
            job = jobs.get(job_id)
            if not job:
                yield f"data: {json.dumps({'error': 'not found'})}\n\n"
                break
            payload = {
                "job_id": job_id,
                "status": job["status"],
                "step": job["step"],
                "progress": job["progress"],
            }
            yield f"data: {json.dumps(payload)}\n\n"
            if job["status"] in (JobStatus.done, JobStatus.failed):
                break
            await asyncio.sleep(1)

    return StreamingResponse(stream(), media_type="text/event-stream")


@router.get("/result/{job_id}", response_model=JobResult)
async def result(job_id: str):
    job = jobs.get(job_id)
    if not job:
        return JSONResponse(status_code=404, content={"error": "not found"})
    res = job.get("result") or {}
    return JobResult(
        job_id=job_id,
        status=job["status"],
        video_url=res.get("video_url"),
        poster_url=res.get("poster_url"),
        caption_url=res.get("caption_url"),
        error=job.get("error"),
    )
