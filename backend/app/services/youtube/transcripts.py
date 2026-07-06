"""Two ways to get a transcript, tried in order:

1. youtube-transcript-api - fast, gives you clean timestamped segments.
2. yt-dlp downloading the auto-gen/manual VTT subtitles as a fallback, since
   the transcript API alone kept 404ing on some videos during testing (auto
   captions disabled, or region-locked, who knows).

Missing transcript just returns [] instead of raising - a bad video
shouldn't take down an ingest of 20 others.
"""

from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from app.logging_config import get_logger

from .utils import clean_text

logger = get_logger(__name__)

_TIMESTAMP_RE = re.compile(
    r"(\d{2}):(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[.,](\d{3})"
)
_TAG_RE = re.compile(r"<[^>]+>")
_VTT_HEADERS = ("WEBVTT", "Kind:", "Language:", "NOTE")


@dataclass(slots=True)
class TranscriptSegment:
    text: str
    start: float
    duration: float


class RateLimitError(RuntimeError):
    """Raised when YouTube responds with HTTP 429 during extraction."""


def _is_rate_limit(exc: Exception) -> bool:
    text = str(exc).lower()
    return "429" in text or "too many requests" in text


def fetch_transcript(
    video_id: str,
    languages: list[str] | None = None,
    cookies_file: str | Path | None = None,
) -> list[TranscriptSegment]:
    """Return timestamped transcript segments for ``video_id`` (or ``[]``)."""

    languages = languages or ["en"]
    segments = _fetch_via_api(video_id, languages)
    if segments:
        return segments
    return _fetch_via_ytdlp(video_id, languages, cookies_file)


def _fetch_via_api(
    video_id: str, languages: list[str]
) -> list[TranscriptSegment]:
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError:  # pragma: no cover - dependency missing
        return []

    try:
        raw = YouTubeTranscriptApi.get_transcript(video_id, languages=languages)
    except Exception as exc:  # noqa: BLE001
        if _is_rate_limit(exc):
            raise RateLimitError(str(exc)) from exc
        logger.info("transcript-api miss for %s: %s", video_id, exc)
        return []

    segments: list[TranscriptSegment] = []
    for item in raw:
        text = clean_text(item.get("text", ""))
        if text:
            segments.append(
                TranscriptSegment(
                    text=text,
                    start=float(item.get("start", 0.0)),
                    duration=float(item.get("duration", 0.0)),
                )
            )
    return segments


def _fetch_via_ytdlp(
    video_id: str,
    languages: list[str],
    cookies_file: str | Path | None,
) -> list[TranscriptSegment]:
    from yt_dlp import YoutubeDL

    with tempfile.TemporaryDirectory(prefix="ytrag-subs-") as tmp:
        outtmpl = str(Path(tmp) / "%(id)s.%(ext)s")
        opts: dict = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": languages + ["en"],
            "subtitlesformat": "vtt",
            "outtmpl": outtmpl,
        }
        if cookies_file:
            opts["cookiefile"] = str(cookies_file)
        try:
            with YoutubeDL(opts) as ydl:
                ydl.download([f"https://www.youtube.com/watch?v={video_id}"])
        except Exception as exc:  # noqa: BLE001
            if _is_rate_limit(exc):
                raise RateLimitError(str(exc)) from exc
            logger.info("yt-dlp subtitle miss for %s: %s", video_id, exc)
            return []

        vtt_files = sorted(Path(tmp).glob("*.vtt"))
        if not vtt_files:
            return []
        return parse_vtt(vtt_files[0].read_text(encoding="utf-8", errors="ignore"))


def parse_vtt(content: str) -> list[TranscriptSegment]:
    """Parse a WebVTT subtitle string into deduplicated transcript segments.

    TODO: the last_text dedup check is a blunt instrument - auto-generated
    VTT files repeat the previous line as "rolling" context for karaoke-style
    captions, and comparing against only the immediately preceding line
    mostly works but I've seen edge cases slip through on longer videos.
    """

    segments: list[TranscriptSegment] = []
    start: float | None = None
    end: float | None = None
    buffer: list[str] = []
    last_text = ""

    def flush() -> None:
        nonlocal start, end, buffer, last_text
        if start is not None and buffer:
            text = clean_text(_TAG_RE.sub("", " ".join(buffer)))
            if text and text != last_text:
                segments.append(
                    TranscriptSegment(
                        text=text, start=start, duration=max((end or start) - start, 0.0)
                    )
                )
                last_text = text
        start = end = None
        buffer = []

    for line in content.splitlines():
        match = _TIMESTAMP_RE.search(line)
        if match:
            flush()
            h1, m1, s1, ms1, h2, m2, s2, ms2 = (int(g) for g in match.groups())
            start = h1 * 3600 + m1 * 60 + s1 + ms1 / 1000
            end = h2 * 3600 + m2 * 60 + s2 + ms2 / 1000
        elif line.strip() and not line.startswith(_VTT_HEADERS):
            buffer.append(line.strip())
    flush()
    return segments
