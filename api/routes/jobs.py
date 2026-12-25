"""Routes for creating, monitoring, and cancelling compression jobs."""

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from api.services.job_manager import JobStatusResponse, job_manager
from core.models import CompressionJobConfig, MediaType
from core.scanner import scan_paths

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


class CreateJobRequest(BaseModel):
    paths: list[str]
    recursive: bool = True
    media_filter: Optional[MediaType] = None
    include_patterns: Optional[list[str]] = None
    exclude_patterns: Optional[list[str]] = None
    config: CompressionJobConfig = Field(default_factory=CompressionJobConfig)


@router.post("", response_model=JobStatusResponse)
def create_job(req: CreateJobRequest) -> JobStatusResponse:
    """Scan paths and start an asynchronous batch compression job."""
    items = scan_paths(
        [Path(p) for p in req.paths],
        recursive=req.recursive,
        media_filter=req.media_filter,
        include_patterns=req.include_patterns,
        exclude_patterns=req.exclude_patterns,
    )
    if not items:
        raise HTTPException(status_code=400, detail="No supported media files found for the given paths.")
    return job_manager.create_job(items, req.config)


@router.get("/{job_id}", response_model=JobStatusResponse)
def get_job(job_id: str) -> JobStatusResponse:
    """Get current status and summary of a compression job."""
    job = job_manager.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@router.post("/{job_id}/cancel", response_model=JobStatusResponse)
def cancel_job(job_id: str) -> JobStatusResponse:
    """Request cancellation of an active compression job."""
    job = job_manager.cancel_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@router.get("/{job_id}/events")
async def stream_job_events(job_id: str) -> StreamingResponse:
    """Stream real-time SSE progress events for a compression job."""
    if job_manager.get_job(job_id) is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return StreamingResponse(
        job_manager.stream_events(job_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
