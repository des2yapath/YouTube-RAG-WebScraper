"""ytsearch trick - no API key, just ask yt-dlp for "ytsearchN:query"."""

from __future__ import annotations

from app.logging_config import get_logger
from app.schemas.models import VideoMetadata

from .metadata import YouTubeError, _to_metadata, _ydl_opts

logger = get_logger(__name__)


def search_videos(query: str, max_results: int = 10) -> list[VideoMetadata]:
    """Search YouTube and return lightweight metadata for the top results."""

    from yt_dlp import YoutubeDL

    search_term = f"ytsearch{max_results}:{query}"
    try:
        with YoutubeDL(_ydl_opts(extract_flat=True)) as ydl:
            info = ydl.extract_info(search_term, download=False)
    except Exception as exc:  # noqa: BLE001
        raise YouTubeError(f"Search failed for {query!r}: {exc}") from exc

    entries = (info or {}).get("entries") or []
    return [_to_metadata(entry) for entry in entries if entry]
