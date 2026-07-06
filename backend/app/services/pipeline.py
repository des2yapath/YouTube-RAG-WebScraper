"""This is the actual worker that runs when you hit /index. Takes a url or a
search query, pulls transcripts, chunks + embeds them, writes to the KB.

Bit of history: originally this fetched transcripts one at a time and it was
painfully slow for anything with more than ~10 videos, hence the thread pool.
The backoff/retry stuff got added after YouTube started throttling us during
testing - don't remove it even though it makes the happy path slightly harder
to read.
"""

from __future__ import annotations

import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed

from app.config import Settings, get_settings
from app.logging_config import get_logger
from app.schemas.models import JobStatus, VideoMetadata
from app.services.jobs import JobStore, job_store
from app.services.rag.chunking import chunk_segments
from app.services.rag.embeddings import get_embedder
from app.services.rag.knowledge_base import KnowledgeBase
from app.services.youtube.metadata import get_video_metadata, resolve_video_ids
from app.services.youtube.search import search_videos
from app.services.youtube.transcripts import (
    RateLimitError,
    TranscriptSegment,
    fetch_transcript,
)

logger = get_logger(__name__)

_SLUG_RE = re.compile(r"[^a-z0-9]+")

# Per-kb_id locks serialize ingests that target the same knowledge base so two
# concurrent jobs can't clobber each other's read-modify-write of the KB.
_KB_LOCKS_GUARD = threading.Lock()
_KB_LOCKS: dict[str, threading.Lock] = {}


def _kb_lock(kb_id: str) -> threading.Lock:
    with _KB_LOCKS_GUARD:
        lock = _KB_LOCKS.get(kb_id)
        if lock is None:
            lock = threading.Lock()
            _KB_LOCKS[kb_id] = lock
        return lock


def slugify(value: str, max_len: int = 40) -> str:
    slug = _SLUG_RE.sub("-", value.lower()).strip("-")
    return slug[:max_len] or uuid.uuid4().hex[:8]


def generate_kb_id(url: str | None, query: str | None) -> str:
    base = query or url or "kb"
    return f"{slugify(base)}-{uuid.uuid4().hex[:6]}"


def _resolve_video_ids(
    url: str | None, query: str | None, max_results: int
) -> list[str]:
    if query:
        results = search_videos(query, max_results=max_results)
        return [r.video_id for r in results if r.video_id]
    if url:
        return resolve_video_ids(url, max_results=max_results)
    raise ValueError("Either 'url' or 'query' must be provided")


def _fetch_with_backoff(
    video_id: str,
    languages: list[str],
    cookies_file: str | None,
    base_delay: float,
    max_backoff: float,
    max_retries: int = 5,
) -> tuple[VideoMetadata | None, list[TranscriptSegment]]:
    """Fetch metadata + transcript for one video, retrying on rate limits."""

    # max_retries=5 was picked by trial and error, bump it if YouTube gets
    # more aggressive with throttling
    delay = base_delay
    attempt = 0
    while True:
        try:
            metadata = get_video_metadata(video_id)
            segments = fetch_transcript(
                video_id, languages=languages, cookies_file=cookies_file
            )
            if base_delay:
                time.sleep(base_delay)
            return metadata, segments
        except RateLimitError:
            attempt += 1
            if attempt > max_retries:
                logger.warning("Giving up on %s after %d 429s", video_id, attempt)
                return None, []
            delay = min(max(delay * 2, 1.0), max_backoff)
            logger.info("Rate limited on %s; backing off %.1fs", video_id, delay)
            time.sleep(delay)
        except Exception as exc:  # noqa: BLE001 - per-video failures are non-fatal
            # TODO: this swallows everything (private videos, deleted videos,
            # network blips, whatever) into one bucket. Would be nice to
            # distinguish "will never work" from "try again later" someday.
            logger.warning("Failed to fetch %s: %s", video_id, exc)
            return None, []


def run_ingest(
    *,
    job_id: str,
    kb_id: str,
    url: str | None,
    query: str | None,
    max_results: int,
    settings: Settings | None = None,
    store: JobStore | None = None,
) -> dict:
    """Runs the full pipeline and pushes progress updates to the job store
    as it goes, so the frontend has something to show on the progress bar.
    """

    settings = settings or get_settings()
    store = store or job_store
    settings.ensure_data_dir()

    store.update(
        job_id, status=JobStatus.RUNNING, message="Resolving videos", progress=0.05
    )
    video_ids = _resolve_video_ids(url, query, max_results)
    if not video_ids:
        raise ValueError("No videos found to index")

    # Serialize on kb_id so concurrent jobs targeting the same KB don't clobber
    # each other's load -> add -> persist cycle.
    with _kb_lock(kb_id):
        kb = KnowledgeBase.load(kb_id, settings=settings, embedder=get_embedder())

        # Resume support: skip videos already indexed.
        already = set(kb.videos)
        pending = [vid for vid in video_ids if vid not in already]
        cookies_file = str(settings.cookies_file) if settings.cookies_file else None

        total = len(pending)
        indexed_videos = 0
        total_chunks = 0
        skipped: list[str] = []
        completed = 0

        if total == 0:
            result = {
                "kb_id": kb_id,
                "videos_requested": len(video_ids),
                "videos_indexed": 0,
                "chunks_indexed": 0,
                "skipped_video_ids": [],
                "already_indexed": len(already),
            }
            store.update(
                job_id,
                status=JobStatus.COMPLETED,
                message="Nothing new to index (all videos already present)",
                progress=1.0,
                result=result,
            )
            return result

        workers = max(1, min(settings.transcript_workers, total))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {
                pool.submit(
                    _fetch_with_backoff,
                    vid,
                    settings.transcript_languages,
                    cookies_file,
                    settings.request_delay,
                    settings.max_backoff,
                ): vid
                for vid in pending
            }
            for future in as_completed(futures):
                vid = futures[future]
                completed += 1
                store.update(
                    job_id,
                    message=f"Processed {completed}/{total} videos",
                    progress=round(0.1 + 0.85 * (completed / total), 3),
                )
                metadata, segments = future.result()
                if metadata is None:
                    skipped.append(vid)
                    continue
                if not segments:
                    kb.add_video(metadata, [])
                    skipped.append(vid)
                    continue
                chunks = chunk_segments(
                    segments,
                    chunk_size=settings.chunk_size,
                    chunk_overlap=settings.chunk_overlap,
                )
                added = kb.add_video(metadata, chunks)
                total_chunks += added
                indexed_videos += 1
                kb.persist()  # crash-safe checkpoint after each video

        kb.persist()
        result = {
            "kb_id": kb_id,
            "videos_requested": len(video_ids),
            "videos_indexed": indexed_videos,
            "chunks_indexed": total_chunks,
            "skipped_video_ids": skipped,
            "already_indexed": len(already),
        }
        store.update(
            job_id,
            status=JobStatus.COMPLETED,
            message=f"Indexed {indexed_videos}/{total} videos, {total_chunks} chunks",
            progress=1.0,
            result=result,
        )
        return result


def run_ingest_safe(**kwargs) -> None:
    """Same as run_ingest but catches everything so a bug here doesn't just
    vanish into BackgroundTasks - the job gets marked failed instead of
    silently hanging in "running" forever.
    """

    job_id = kwargs["job_id"]
    store: JobStore = kwargs.get("store") or job_store
    try:
        run_ingest(**kwargs)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Ingest job %s failed", job_id)
        store.update(
            job_id,
            status=JobStatus.FAILED,
            message="Ingestion failed",
            error=str(exc),
        )
