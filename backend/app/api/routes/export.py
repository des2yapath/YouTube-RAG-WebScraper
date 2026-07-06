"""Dump a knowledge base's chunks to a file - json/jsonl/csv/parquet, pick your poison."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Path, Query
from fastapi.responses import FileResponse

from app.config import get_settings
from app.schemas.models import KB_ID_PATTERN
from app.services.export import ExportFormat, export_chunks, export_extension
from app.services.rag.embeddings import get_embedder
from app.services.rag.knowledge_base import KnowledgeBase

router = APIRouter()

_MEDIA_TYPES = {
    "json": "application/json",
    "jsonl": "application/x-ndjson",
    "csv": "text/csv",
    "parquet": "application/octet-stream",
}


@router.get("/{kb_id}")
def export_kb(
    kb_id: str = Path(..., pattern=KB_ID_PATTERN),
    fmt: ExportFormat = Query(default="jsonl", alias="format"),
) -> FileResponse:
    settings = get_settings()
    kb = KnowledgeBase.load(kb_id, settings=settings, embedder=get_embedder())
    if not kb.exists():
        raise HTTPException(
            status_code=404, detail=f"Knowledge base {kb_id!r} not found."
        )
    if not kb.chunks:
        raise HTTPException(
            status_code=400, detail="Knowledge base has no chunks to export."
        )

    # regenerates the file every time - fine for now, could cache by kb version later
    out_path = settings.export_dir / f"{kb_id}_rag.{export_extension(fmt)}"
    export_chunks(kb.chunks, out_path, fmt)
    return FileResponse(
        path=out_path,
        media_type=_MEDIA_TYPES[fmt],
        filename=out_path.name,
    )
