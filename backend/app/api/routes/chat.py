"""Ask a question against an indexed video (or set of videos)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Path

from app.config import get_settings
from app.logging_config import get_logger
from app.schemas.models import (
    KB_ID_PATTERN,
    ChatRequest,
    ChatResponse,
    KnowledgeBaseInfo,
)
from app.services.rag.embeddings import get_embedder
from app.services.rag.knowledge_base import KnowledgeBase
from app.services.rag.llm import get_llm

logger = get_logger(__name__)
router = APIRouter()


@router.post("", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    settings = get_settings()
    kb = KnowledgeBase.load(req.kb_id, settings=settings, embedder=get_embedder())
    if not kb.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Knowledge base {req.kb_id!r} not found. Index a video first.",
        )

    sources = kb.search(req.question, top_k=req.top_k)
    llm = get_llm()
    answer = llm.answer(req.question, sources)
    return ChatResponse(
        answer=answer,
        sources=sources,
        kb_id=req.kb_id,
        provider=llm.name,
    )


@router.get("/{kb_id}/info", response_model=KnowledgeBaseInfo)
def kb_info(kb_id: str = Path(..., pattern=KB_ID_PATTERN)) -> KnowledgeBaseInfo:
    settings = get_settings()
    kb = KnowledgeBase.load(kb_id, settings=settings, embedder=get_embedder())
    if not kb.exists():
        raise HTTPException(
            status_code=404, detail=f"Knowledge base {kb_id!r} not found."
        )
    return kb.info()
