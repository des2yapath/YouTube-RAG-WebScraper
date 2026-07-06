"""One KnowledgeBase = one folder under data_dir/<kb_id>/ with three files:
vectors.npy (the embeddings), chunks.jsonl (the actual text + timestamps),
meta.json (which videos are in here + which embedder made the vectors).

Kept it as flat files instead of sqlite/whatever mainly to keep this hostable
anywhere without extra infra. Might revisit if a KB ever gets huge.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.config import Settings, get_settings
from app.logging_config import get_logger
from app.schemas.models import KnowledgeBaseInfo, Source, VideoMetadata

from .chunking import Chunk
from .embeddings import Embedder, get_embedder
from .vector_store import VectorStore

logger = get_logger(__name__)


class KnowledgeBase:
    def __init__(
        self,
        kb_id: str,
        base_dir: Path,
        embedder: Embedder,
    ) -> None:
        self.kb_id = kb_id
        self.dir = base_dir / kb_id
        # Defense in depth: never let a kb_id escape the data directory.
        if not self.dir.resolve().is_relative_to(base_dir.resolve()):
            raise ValueError(f"Invalid kb_id {kb_id!r}: resolves outside data dir")
        self.embedder = embedder
        self.chunks: list[dict] = []
        self.videos: dict[str, VideoMetadata] = {}
        self.store = VectorStore(dim=embedder.dim)

    # --- paths ------------------------------------------------------------
    @property
    def vectors_path(self) -> Path:
        return self.dir / "vectors.npy"

    @property
    def chunks_path(self) -> Path:
        return self.dir / "chunks.jsonl"

    @property
    def meta_path(self) -> Path:
        return self.dir / "meta.json"

    def exists(self) -> bool:
        return self.meta_path.exists()

    # --- loading / saving -------------------------------------------------
    @classmethod
    def load(
        cls,
        kb_id: str,
        settings: Settings | None = None,
        embedder: Embedder | None = None,
    ) -> KnowledgeBase:
        settings = settings or get_settings()
        embedder = embedder or get_embedder()
        kb = cls(kb_id, settings.data_dir, embedder)
        if kb.chunks_path.exists():
            with kb.chunks_path.open("r", encoding="utf-8") as fh:
                kb.chunks = [json.loads(line) for line in fh if line.strip()]
        if kb.meta_path.exists():
            meta = json.loads(kb.meta_path.read_text(encoding="utf-8"))
            for video in meta.get("videos", []):
                kb.videos[video["video_id"]] = VideoMetadata(**video)
        kb.store = VectorStore.load(kb.vectors_path, dim=embedder.dim)
        # TODO: if someone indexes with hashing then switches EMBEDDING_PROVIDER
        # to gemini, this will silently load a dimension-mismatched vector store.
        # Should probably check meta["embedding_provider"] against the current
        # embedder and refuse to load (or auto re-embed) instead of just hoping.
        return kb

    def persist(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        self.store.save(self.vectors_path)
        with self.chunks_path.open("w", encoding="utf-8") as fh:
            for chunk in self.chunks:
                fh.write(json.dumps(chunk, ensure_ascii=False) + "\n")
        meta = {
            "kb_id": self.kb_id,
            "embedding_provider": self.embedder.name,
            "embedding_dim": self.embedder.dim,
            "videos": [v.model_dump() for v in self.videos.values()],
        }
        self.meta_path.write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    # --- mutation ---------------------------------------------------------
    def add_video(self, metadata: VideoMetadata, chunks: list[Chunk]) -> int:
        """Embed and append a video's chunks. Returns the chunk count added."""

        if not chunks:
            self.videos[metadata.video_id] = metadata
            return 0
        vectors = self.embedder.embed([c.text for c in chunks])
        self.store.add(vectors)
        for chunk in chunks:
            self.chunks.append(
                {
                    "video_id": metadata.video_id,
                    "title": metadata.title,
                    "url": metadata.url,
                    "text": chunk.text,
                    "start": chunk.start,
                    "end": chunk.end,
                }
            )
        self.videos[metadata.video_id] = metadata
        return len(chunks)

    # --- retrieval --------------------------------------------------------
    def search(self, question: str, top_k: int = 5) -> list[Source]:
        if not self.chunks:
            return []
        query_vec = self.embedder.embed_one(question)
        hits = self.store.search(query_vec, top_k=top_k)
        sources: list[Source] = []
        for idx, score in hits:
            if idx >= len(self.chunks):
                continue
            record = self.chunks[idx]
            sources.append(
                Source(
                    video_id=record["video_id"],
                    title=record["title"],
                    url=record["url"],
                    chunk_text=record["text"],
                    score=score,
                    start=record.get("start"),
                )
            )
        return sources

    def info(self) -> KnowledgeBaseInfo:
        return KnowledgeBaseInfo(
            kb_id=self.kb_id,
            chunk_count=len(self.chunks),
            video_count=len(self.videos),
            videos=list(self.videos.values()),
            embedding_provider=self.embedder.name,
            embedding_dim=self.embedder.dim,
        )
