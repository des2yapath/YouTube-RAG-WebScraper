"""Lets the frontend show a preview of matching videos before committing to
an index job - nobody wants to index 50 random videos by accident.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.config import get_settings
from app.logging_config import get_logger
from app.schemas.models import SearchRequest, SearchResponse
from app.services.youtube.metadata import YouTubeError
from app.services.youtube.search import search_videos

logger = get_logger(__name__)
router = APIRouter()


@router.post("", response_model=SearchResponse)
def search(req: SearchRequest) -> SearchResponse:
    settings = get_settings()
    max_results = min(req.max_results, settings.max_search_results)
    try:
        results = search_videos(req.query, max_results=max_results)
    except YouTubeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return SearchResponse(query=req.query, results=results)
