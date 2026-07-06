"""Just a dict with a lock around it, honestly. Good enough for a single
process. If this ever needs to run as multiple replicas, jobs won't be
visible across instances - would need Redis or similar at that point.
Not worth the complexity right now for what this is.
"""

from __future__ import annotations

import threading
import uuid
from datetime import UTC, datetime

from app.schemas.models import JobInfo, JobStatus


def _now() -> datetime:
    return datetime.now(UTC)


class JobStore:
    def __init__(self) -> None:
        self._jobs: dict[str, JobInfo] = {}
        self._lock = threading.Lock()

    def create(self, kb_id: str | None = None) -> JobInfo:
        job_id = uuid.uuid4().hex
        now = _now()
        job = JobInfo(
            job_id=job_id,
            kb_id=kb_id,
            status=JobStatus.PENDING,
            message="Queued",
            created_at=now,
            updated_at=now,
        )
        with self._lock:
            self._jobs[job_id] = job
        return job

    def get(self, job_id: str) -> JobInfo | None:
        with self._lock:
            return self._jobs.get(job_id)

    def update(
        self,
        job_id: str,
        *,
        status: JobStatus | None = None,
        message: str | None = None,
        progress: float | None = None,
        kb_id: str | None = None,
        error: str | None = None,
        result: dict | None = None,
    ) -> JobInfo | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                return None
            if status is not None:
                job.status = status
            if message is not None:
                job.message = message
            if progress is not None:
                job.progress = progress
            if kb_id is not None:
                job.kb_id = kb_id
            if error is not None:
                job.error = error
            if result is not None:
                job.result = result
            job.updated_at = _now()
            return job


job_store = JobStore()
