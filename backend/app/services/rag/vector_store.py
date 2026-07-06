"""Uses FAISS if it's installed, otherwise falls back to a plain numpy
brute-force search. For the size of corpora this thing actually indexes
(a handful of videos worth of transcript chunks) brute force is genuinely
fine - FAISS only really starts mattering once you're in the tens of
thousands of vectors.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from app.logging_config import get_logger

logger = get_logger(__name__)

try:  # pragma: no cover - exercised implicitly depending on environment
    import faiss  # type: ignore

    _HAS_FAISS = True
except Exception:  # noqa: BLE001
    _HAS_FAISS = False


class VectorStore:
    """In-memory vector index that can persist to / load from disk."""

    def __init__(self, dim: int) -> None:
        self.dim = dim
        self._vectors = np.zeros((0, dim), dtype=np.float32)
        self._faiss_index = faiss.IndexFlatIP(dim) if _HAS_FAISS else None

    @property
    def backend(self) -> str:
        return "faiss" if self._faiss_index is not None else "numpy"

    def __len__(self) -> int:
        return int(self._vectors.shape[0])

    def add(self, vectors: np.ndarray) -> None:
        if vectors.size == 0:
            return
        vectors = np.ascontiguousarray(vectors.astype(np.float32))
        if vectors.shape[1] != self.dim:
            raise ValueError(
                f"Expected vectors of dim {self.dim}, got {vectors.shape[1]}"
            )
        self._vectors = np.vstack([self._vectors, vectors])
        if self._faiss_index is not None:
            self._faiss_index.add(vectors)

    def search(self, query: np.ndarray, top_k: int) -> list[tuple[int, float]]:
        """Return ``(index, score)`` tuples sorted by descending similarity."""

        if len(self) == 0:
            return []
        query = np.ascontiguousarray(query.astype(np.float32).reshape(1, -1))
        k = min(top_k, len(self))
        if self._faiss_index is not None:
            scores, idx = self._faiss_index.search(query, k)
            return [
                (int(i), float(s))
                for i, s in zip(idx[0], scores[0], strict=True)
                if i != -1
            ]
        sims = (self._vectors @ query[0]).astype(np.float32)
        top = np.argsort(-sims)[:k]
        return [(int(i), float(sims[i])) for i in top]

    def save(self, path: Path) -> None:
        # only the raw vectors get persisted - on load() we just re-add() them
        # and let faiss rebuild its index in memory, simpler than serializing
        # faiss's own index format
        path.parent.mkdir(parents=True, exist_ok=True)
        np.save(path, self._vectors)

    @classmethod
    def load(cls, path: Path, dim: int) -> VectorStore:
        store = cls(dim=dim)
        if path.exists():
            vectors = np.load(path)
            store.add(vectors)
        return store
