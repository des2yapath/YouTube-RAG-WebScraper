"""Poll this to see how an ingest job is doing."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas.models import JobInfo
from app.services.jobs import job_store

router = APIRouter()


@router.get("/{job_id}", response_model=JobInfo)
def get_job(job_id: str) -> JobInfo:
    job = job_store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job
