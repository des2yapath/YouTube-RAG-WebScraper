"""Kick off indexing for a video/playlist/search query. Runs in the background
so we can return immediately and let the client poll /jobs for progress.
"""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, HTTPException

from app.config import get_settings
from app.logging_config import get_logger
from app.schemas.models import IngestRequest, IngestResponse, JobStatus
from app.services.jobs import job_store
from app.services.pipeline import generate_kb_id, run_ingest_safe

logger = get_logger(__name__)
router = APIRouter()


@router.post("", response_model=IngestResponse, status_code=202)
def create_index(req: IngestRequest, background_tasks: BackgroundTasks) -> IngestResponse:
    if not req.url and not req.query:
        raise HTTPException(status_code=422, detail="Provide either 'url' or 'query'.")

    settings = get_settings()
    kb_id = req.kb_id or generate_kb_id(req.url, req.query)
    job = job_store.create(kb_id=kb_id)

    # NOTE: BackgroundTasks runs in-process, so this won't survive a restart
    # mid-job. Fine for single-instance deploys, would need a real queue
    # (celery/rq/whatever) if this ever needs to scale horizontally.
    background_tasks.add_task(
        run_ingest_safe,
        job_id=job.job_id,
        kb_id=kb_id,
        url=req.url,
        query=req.query,
        max_results=min(req.max_results, settings.max_search_results),
    )

    target = req.query or req.url
    return IngestResponse(
        job_id=job.job_id,
        kb_id=kb_id,
        status=JobStatus.PENDING,
        message=f"Started indexing {target!r}",
    )
