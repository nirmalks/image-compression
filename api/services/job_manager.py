"""In-memory job manager for asynchronous batch compression and SSE progress."""

import asyncio
import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import AsyncIterator, Literal, Optional

from pydantic import BaseModel

from core.models import CompressionJobConfig, FileResult, JobSummary, MediaItem
from core.runner import run_batch


class JobStatusResponse(BaseModel):
    """Serializable snapshot of a compression job."""

    job_id: str
    status: Literal["queued", "running", "completed", "cancelled", "failed"]
    total_files: int
    completed_files: int
    cancelled: bool = False
    error: Optional[str] = None
    summary: Optional[JobSummary] = None


@dataclass
class _ManagedJob:
    job_id: str
    items: list[MediaItem]
    config: CompressionJobConfig
    status: Literal["queued", "running", "completed", "cancelled", "failed"] = "queued"
    completed_files: int = 0
    error: Optional[str] = None
    summary: Optional[JobSummary] = None
    cancel_event: threading.Event = field(default_factory=threading.Event)
    events: list[dict] = field(default_factory=list)
    condition: threading.Condition = field(default_factory=threading.Condition)

    def to_response(self) -> JobStatusResponse:
        return JobStatusResponse(
            job_id=self.job_id,
            status=self.status,
            total_files=len(self.items),
            completed_files=self.completed_files,
            cancelled=self.cancel_event.is_set(),
            error=self.error,
            summary=self.summary,
        )


class JobManager:
    """Thread-safe in-memory manager for local compression jobs."""

    def __init__(self, max_concurrent_jobs: int = 2) -> None:
        self._jobs: dict[str, _ManagedJob] = {}
        self._lock = threading.Lock()
        self._executor = ThreadPoolExecutor(max_workers=max_concurrent_jobs)

    def create_job(self, items: list[MediaItem], config: CompressionJobConfig) -> JobStatusResponse:
        """Create and enqueue a new batch compression job."""
        job_id = uuid.uuid4().hex[:12]
        job = _ManagedJob(job_id=job_id, items=items, config=config)
        with self._lock:
            self._jobs[job_id] = job
        self._executor.submit(self._run_job, job)
        return job.to_response()

    def get_job(self, job_id: str) -> Optional[JobStatusResponse]:
        """Return current job status or None if unknown."""
        with self._lock:
            job = self._jobs.get(job_id)
            return job.to_response() if job else None

    def cancel_job(self, job_id: str) -> Optional[JobStatusResponse]:
        """Request cancellation of a running or queued job."""
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
        job.cancel_event.set()
        with job.condition:
            if job.status in {"queued", "running"}:
                job.events.append({"type": "cancelling", "job_id": job.job_id})
                job.condition.notify_all()
        return job.to_response()

    def _run_job(self, job: _ManagedJob) -> None:
        with job.condition:
            job.status = "running"
            job.events.append(
                {
                    "type": "started",
                    "job_id": job.job_id,
                    "total_files": len(job.items),
                }
            )
            job.condition.notify_all()

        def _on_progress(completed: int, total: int, res: FileResult) -> None:
            with job.condition:
                job.completed_files = completed
                job.events.append(
                    {
                        "type": "progress",
                        "completed": completed,
                        "total": total,
                        "result": res.model_dump(mode="json"),
                    }
                )
                job.condition.notify_all()

        try:
            summary = run_batch(
                job.items,
                job.config,
                on_progress=_on_progress,
                cancel_event=job.cancel_event,
            )
            with job.condition:
                job.summary = summary
                job.status = "cancelled" if summary.cancelled else "completed"
                job.events.append(
                    {
                        "type": "done",
                        "status": job.status,
                        "summary": summary.model_dump(mode="json"),
                    }
                )
                job.condition.notify_all()
        except Exception as exc:
            with job.condition:
                job.status = "failed"
                job.error = str(exc)
                job.events.append({"type": "error", "error": str(exc)})
                job.condition.notify_all()

    async def stream_events(self, job_id: str) -> AsyncIterator[str]:
        """Yield SSE-formatted event strings for a job until completion."""
        with self._lock:
            job = self._jobs.get(job_id)
        if job is None:
            yield f"data: {json.dumps({'type': 'error', 'error': 'Job not found'})}\n\n"
            return

        cursor = 0
        while True:
            batch, done = await asyncio.to_thread(self._wait_for_events, job, cursor)
            for evt in batch:
                yield f"data: {json.dumps(evt)}\n\n"
                cursor += 1
            if done and cursor >= len(job.events):
                break

    @staticmethod
    def _wait_for_events(job: _ManagedJob, cursor: int) -> tuple[list[dict], bool]:
        with job.condition:
            while cursor >= len(job.events) and job.status in {"queued", "running"}:
                job.condition.wait(timeout=0.5)
            batch = list(job.events[cursor:])
            done = job.status in {"completed", "cancelled", "failed"}
            return batch, done


job_manager = JobManager()
