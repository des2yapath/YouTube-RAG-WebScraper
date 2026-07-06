"""All the pydantic models for what goes over the wire. Keeping these
separate from the internal dataclasses (Chunk, TranscriptSegment etc) on
purpose, don't want API contract changes forcing internal refactors.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field

# kb_id is used to build filesystem paths, so restrict it to a safe character
# set (no path separators or "..") to prevent path traversal.
KB_ID_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"


class JobStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class VideoMetadata(BaseModel):
    video_id: str
    title: str
    url: str
    channel: str | None = None
    duration: int | None = Field(default=None, description="Duration in seconds.")
    upload_date: str | None = None
    view_count: int | None = None
    description: str | None = None
    thumbnail: str | None = None


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1)
    max_results: int = Field(default=10, ge=1, le=50)


class SearchResponse(BaseModel):
    query: str
    results: list[VideoMetadata]


class IngestRequest(BaseModel):
    """Index a YouTube URL (video, playlist, or channel) or a search query."""

    url: str | None = Field(
        default=None, description="A YouTube video/playlist/channel URL or ID."
    )
    query: str | None = Field(
        default=None, description="A search query; top results are indexed."
    )
    kb_id: str | None = Field(
        default=None,
        pattern=KB_ID_PATTERN,
        description="Knowledge base id to write into. Auto-generated if omitted.",
    )
    max_results: int = Field(default=5, ge=1, le=50)


class IngestResponse(BaseModel):
    job_id: str
    kb_id: str
    status: JobStatus
    message: str


class JobInfo(BaseModel):
    job_id: str
    kb_id: str | None = None
    status: JobStatus
    message: str = ""
    progress: float = 0.0
    created_at: datetime
    updated_at: datetime
    error: str | None = None
    result: dict | None = None


class Source(BaseModel):
    video_id: str
    title: str
    url: str
    chunk_text: str
    score: float
    start: float | None = Field(
        default=None, description="Transcript start time in seconds, if available."
    )


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1)
    kb_id: str = Field(..., pattern=KB_ID_PATTERN)
    top_k: int = Field(default=5, ge=1, le=20)


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    kb_id: str
    provider: str


class KnowledgeBaseInfo(BaseModel):
    kb_id: str
    chunk_count: int
    video_count: int
    videos: list[VideoMetadata] = Field(default_factory=list)
    embedding_provider: str
    embedding_dim: int


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    environment: str
    embedding_provider: str
    llm_provider: str
    gemini_enabled: bool
