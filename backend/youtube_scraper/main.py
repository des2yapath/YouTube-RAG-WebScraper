"""CLI for when you don't want to spin up the whole API/frontend just to
index one channel. Same pipeline underneath, just synchronous.

Examples
--------
Build a knowledge base from a channel::

    python -m youtube_scraper.main --channel "@some_channel" --knowledge-base \
        --kb-id my-topic --workers 4

Query it::

    python -m youtube_scraper.main --ask "What did they say about X?" \
        --kb-id my-topic

Export the indexed dataset::

    python -m youtube_scraper.main --kb-id my-topic --format parquet \
        --output my-topic.parquet
"""

from __future__ import annotations

import argparse
from pathlib import Path

from app.config import Settings
from app.logging_config import configure_logging, get_logger
from app.services.export import export_chunks
from app.services.jobs import JobStore
from app.services.pipeline import generate_kb_id, run_ingest
from app.services.rag.embeddings import _build_embedder
from app.services.rag.knowledge_base import KnowledgeBase
from app.services.rag.llm import _build_llm
from app.services.youtube.utils import format_timestamp

logger = get_logger("youtube_scraper")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="youtube_scraper",
        description="Scrape YouTube transcripts and query them with RAG.",
    )
    source = parser.add_argument_group("source (choose one)")
    source.add_argument("--video", help="YouTube video ID or URL")
    source.add_argument("--playlist", help="YouTube playlist ID or URL")
    source.add_argument("--channel", help="YouTube channel ID, URL, or @handle")
    source.add_argument("--query", help="Search query; top results are indexed")
    source.add_argument("--ask", help="Query an existing knowledge base")

    parser.add_argument("--kb-id", help="Knowledge base id (auto-generated if omitted)")
    parser.add_argument("--output", help="Output file path for --format export")
    parser.add_argument(
        "--format",
        choices=["json", "jsonl", "csv", "parquet"],
        default="jsonl",
        help="Dataset export format (default: jsonl)",
    )
    parser.add_argument(
        "--workers", type=int, default=4, help="Parallel download threads"
    )
    parser.add_argument(
        "--langs", default="en,en-GB,en-US", help="Comma-separated subtitle languages"
    )
    parser.add_argument(
        "--delay", type=float, default=0.0, help="Base delay between downloads (s)"
    )
    parser.add_argument("--cookies", help="Path to a cookies.txt file for yt-dlp")
    parser.add_argument(
        "--max-results", type=int, default=25, help="Max videos to index"
    )
    parser.add_argument(
        "--top-k", type=int, default=5, help="Results to return for --ask"
    )
    parser.add_argument(
        "--data-dir", default="data", help="Knowledge base storage dir"
    )
    parser.add_argument(
        "--rag", action="store_true", help="Also export a RAG JSONL dataset"
    )
    parser.add_argument(
        "--knowledge-base", action="store_true", help="Build the vector index"
    )
    return parser


def _settings_from_args(args: argparse.Namespace) -> Settings:
    return Settings(
        data_dir=Path(args.data_dir),
        transcript_workers=max(1, args.workers),
        transcript_languages=[s.strip() for s in args.langs.split(",") if s.strip()],
        request_delay=args.delay,
        cookies_file=Path(args.cookies) if args.cookies else None,
    )


def _resolve_source(args: argparse.Namespace) -> tuple[str | None, str | None]:
    if args.video:
        return args.video, None
    if args.playlist:
        return args.playlist, None
    if args.channel:
        return args.channel, None
    if args.query:
        return None, args.query
    return None, None


def _do_ask(args: argparse.Namespace, settings: Settings) -> int:
    if not args.kb_id:
        logger.error("--ask requires --kb-id")
        return 2
    embedder = _build_embedder(settings)
    kb = KnowledgeBase.load(args.kb_id, settings=settings, embedder=embedder)
    if not kb.exists():
        logger.error("Knowledge base %r not found in %s", args.kb_id, settings.data_dir)
        return 1
    sources = kb.search(args.ask, top_k=args.top_k)
    llm = _build_llm(settings)

    print("=" * 60)
    print("Question:\n   " + args.ask)
    print("=" * 60)
    print("\nAnswer:\n" + llm.answer(args.ask, sources) + "\n")
    print(f"Top {len(sources)} sources:")
    for i, src in enumerate(sources, start=1):
        stamp = format_timestamp(src.start)
        ref = f" [{stamp}]" if stamp else ""
        print(f"  [{i}] {src.title}{ref} (score={src.score:.3f})")
        print(f"      {src.chunk_text[:160]}…")
    return 0


def _do_ingest(args: argparse.Namespace, settings: Settings) -> int:
    url, query = _resolve_source(args)
    if not url and not query:
        logger.error("Provide one of --video/--playlist/--channel/--query/--ask")
        return 2

    kb_id = args.kb_id or generate_kb_id(url, query)
    store = JobStore()
    job = store.create(kb_id=kb_id)
    logger.info("Indexing into knowledge base %r ...", kb_id)
    result = run_ingest(
        job_id=job.job_id,
        kb_id=kb_id,
        url=url,
        query=query,
        max_results=args.max_results,
        settings=settings,
        store=store,
    )
    logger.info(
        "Done: %d videos indexed, %d chunks (%d skipped)",
        result["videos_indexed"],
        result["chunks_indexed"],
        len(result["skipped_video_ids"]),
    )

    if args.rag or args.output or args.format != "jsonl":
        embedder = _build_embedder(settings)
        kb = KnowledgeBase.load(kb_id, settings=settings, embedder=embedder)
        out = Path(args.output) if args.output else (
            settings.export_dir / f"{kb_id}_rag.{args.format}"
        )
        export_chunks(kb.chunks, out, args.format)
        logger.info("Exported %d chunks -> %s", len(kb.chunks), out)
    return 0


def main(argv: list[str] | None = None) -> int:
    # TODO: --ask and ingest are mutually exclusive right now, can't do
    # "index this and then immediately ask a question" in one command.
    # Not a big deal, just run it twice, but worth fixing eventually.
    args = build_parser().parse_args(argv)
    configure_logging("INFO")
    settings = _settings_from_args(args)
    settings.ensure_data_dir()
    if args.ask:
        return _do_ask(args, settings)
    return _do_ingest(args, settings)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
