"""URL parsing / text cleanup helpers - all the regex nonsense lives here
so it's not scattered across the other files.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
_WHITESPACE_RE = re.compile(r"\s+")


def is_video_id(value: str) -> bool:
    """Return True if ``value`` looks like a bare 11-char YouTube video id."""

    return bool(_VIDEO_ID_RE.match(value.strip()))


def extract_video_id(url_or_id: str) -> str | None:
    """Extract a video id from a variety of YouTube URL formats or a bare id.

    Supports ``watch?v=``, ``youtu.be/``, ``/shorts/``, ``/embed/`` and a raw id.
    Returns ``None`` when no video id can be found (e.g. a channel URL).
    """

    value = url_or_id.strip()
    if is_video_id(value):
        return value

    parsed = urlparse(value)
    host = (parsed.netloc or "").lower()

    if "youtu.be" in host:
        candidate = parsed.path.lstrip("/").split("/")[0]
        return candidate if is_video_id(candidate) else None

    if "youtube" in host:
        if parsed.path == "/watch":
            values = parse_qs(parsed.query).get("v", [])
            if values and is_video_id(values[0]):
                return values[0]
        for prefix in ("/shorts/", "/embed/", "/v/", "/live/"):
            if parsed.path.startswith(prefix):
                candidate = parsed.path[len(prefix):].split("/")[0]
                return candidate if is_video_id(candidate) else None
    return None


def normalize_youtube_url(url_or_id: str) -> str:
    """Return a canonical watch URL when a video id can be resolved."""

    video_id = extract_video_id(url_or_id)
    if video_id:
        return f"https://www.youtube.com/watch?v={video_id}"
    return url_or_id.strip()


def is_playlist_or_channel(url: str) -> bool:
    """Heuristic: does the URL point at a playlist, channel, or user feed?"""

    parsed = urlparse(url.strip())
    if "list=" in (parsed.query or ""):
        return True
    path = parsed.path or ""
    return any(
        path.startswith(prefix)
        for prefix in ("/channel/", "/c/", "/user/", "/@", "/playlist")
    )


def clean_text(text: str) -> str:
    """Collapse whitespace and strip a transcript/caption string."""

    return _WHITESPACE_RE.sub(" ", text or "").strip()


def format_timestamp(seconds: float | None) -> str:
    """Format seconds as ``H:MM:SS`` (or ``M:SS``) for display."""

    if seconds is None:
        return ""
    total = int(seconds)
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"
