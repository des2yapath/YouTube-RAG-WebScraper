"""Config lives here. Everything is overridable via env vars / .env so we don't
have to touch code just to point at a different data dir or swap providers.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

EmbeddingProvider = Literal["hashing", "sentence-transformers", "gemini"]
LLMProvider = Literal["extractive", "gemini"]


class Settings(BaseSettings):
    """Defaults are picked so this runs out of the box with no API keys -
    hashing embeddings + extractive answers. Flip LLM_PROVIDER to gemini
    (and set GEMINI_API_KEY) once you want real generated answers instead
    of stitched-together transcript snippets.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- App metadata -----------------------------------------------------
    app_name: str = "YouTube RAG WebScraper"
    environment: Literal["development", "production", "test"] = "development"
    log_level: str = "INFO"

    # --- HTTP / CORS ------------------------------------------------------
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000"],
        description="Origins allowed to call the API (the frontend URL).",
    )

    # --- Storage ----------------------------------------------------------
    data_dir: Path = Field(
        default=Path("data"),
        description="Directory where knowledge bases (indexes + chunks) live.",
    )

    # --- Retrieval / RAG --------------------------------------------------
    embedding_provider: EmbeddingProvider = "hashing"
    embedding_dim: int = 512
    sentence_transformer_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    gemini_embedding_model: str = "models/text-embedding-004"

    chunk_size: int = 900
    chunk_overlap: int = 150
    top_k: int = 5

    # --- LLM --------------------------------------------------------------
    llm_provider: LLMProvider = "extractive"
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-2.5-flash"

    # --- YouTube ----------------------------------------------------------
    youtube_api_key: str | None = None
    max_search_results: int = 10
    transcript_languages: list[str] = Field(
        default_factory=lambda: ["en", "en-GB", "en-US"]
    )
    cookies_file: Path | None = Field(
        default=None,
        description="Optional yt-dlp cookies.txt to bypass throttling/age gates.",
    )

    # --- Ingestion concurrency / resilience -------------------------------
    transcript_workers: int = Field(
        default=4, ge=1, le=16, description="Parallel transcript download threads."
    )
    request_delay: float = Field(
        default=0.0, ge=0.0, description="Base delay (s) between transcript fetches."
    )
    max_backoff: float = Field(
        default=60.0, description="Ceiling (s) for exponential backoff on 429s."
    )
    # TODO: make this per-provider eventually, YouTube's rate limits and
    # whatever the embedding backend uses aren't really the same thing

    @property
    def export_dir(self) -> Path:
        return self.data_dir / "exports"

    @property
    def gemini_enabled(self) -> bool:
        return bool(self.gemini_api_key)

    def ensure_data_dir(self) -> Path:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        return self.data_dir


@lru_cache
def get_settings() -> Settings:
    """Cached so we're not re-parsing env vars on every request."""

    return Settings()
