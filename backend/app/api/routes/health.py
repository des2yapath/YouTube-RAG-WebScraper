"""Basic /health check - mostly here so uptime monitors have something to ping."""

from __future__ import annotations

from fastapi import APIRouter

from app import __version__
from app.config import get_settings
from app.schemas.models import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        version=__version__,
        environment=settings.environment,
        embedding_provider=settings.embedding_provider,
        llm_provider=settings.llm_provider,
        gemini_enabled=settings.gemini_enabled,
    )
