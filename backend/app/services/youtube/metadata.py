"""Wraps yt-dlp for pulling video/playlist metadata without needing a YouTube
Data API key. Went with yt-dlp over the official API mainly because it
handles playlists/channels too and there's no quota to worry about.
"""

from __future__ import annotations

from app.logging_config import get_logger
from app.schemas.models import VideoMetadata

from .utils import extract_video_id

logger = get_logger(__name__)


class YouTubeError(RuntimeError):
    """Raised when YouTube extraction fails."""


def _ydl_opts(extract_flat: bool = False) -> dict:
    opts: dict = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": False,
        "ignoreerrors": True,  # one bad video shouldn't kill a whole playlist
    }
    if extract_flat:
        opts["extract_flat"] = "in_playlist"
    return opts


def _to_metadata(info: dict) -> VideoMetadata:
    video_id = info.get("id", "")
    return VideoMetadata(
        video_id=video_id,
        title=info.get("title") or "Untitled",
        url=info.get("webpage_url") or f"https://www.youtube.com/watch?v={video_id}",
        channel=info.get("uploader") or info.get("channel"),
        duration=info.get("duration"),
        upload_date=info.get("upload_date"),
        view_count=info.get("view_count"),
        description=info.get("description"),
        thumbnail=info.get("thumbnail"),
    )


def get_video_metadata(url_or_id: str) -> VideoMetadata:
    """Fetch metadata for a single video."""

    from yt_dlp import YoutubeDL  # local import keeps module import-time light

    video_id = extract_video_id(url_or_id)
    target = (
        f"https://www.youtube.com/watch?v={video_id}" if video_id else url_or_id
    )
    try:
        with YoutubeDL(_ydl_opts()) as ydl:
            info = ydl.extract_info(target, download=False)
    except Exception as exc:  # noqa: BLE001 - normalize all extraction failures
        raise YouTubeError(f"Failed to fetch metadata for {url_or_id!r}: {exc}") from exc

    if not info:
        raise YouTubeError(f"No metadata returned for {url_or_id!r}")
    return _to_metadata(info)


def resolve_video_ids(url: str, max_results: int = 50) -> list[str]:
    """Resolve a URL into a list of video ids.

    A single video resolves to ``[id]``; a playlist or channel resolves to up
    to ``max_results`` ids.
    """

    from yt_dlp import YoutubeDL

    single = extract_video_id(url)
    if single:
        return [single]

    try:
        with YoutubeDL(_ydl_opts(extract_flat=True)) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as exc:  # noqa: BLE001
        raise YouTubeError(f"Failed to resolve {url!r}: {exc}") from exc

    if not info:
        raise YouTubeError(f"No entries found for {url!r}")

    entries = info.get("entries") or []
    ids: list[str] = []
    for entry in entries:
        if not entry:
            continue
        entry_id = entry.get("id")
        if entry_id:
            ids.append(entry_id)
        if len(ids) >= max_results:
            break
    if not ids and info.get("id"):
        ids.append(info["id"])
    return ids
