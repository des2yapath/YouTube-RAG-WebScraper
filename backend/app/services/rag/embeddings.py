"""Three ways to turn text into vectors, pick one via EMBEDDING_PROVIDER.

HashingEmbedder is the default because it needs nothing - no model download,
no API key, works in CI. It's not going to win any benchmarks but it's good
enough to prove the pipeline works end to end. Swap to sentence-transformers
or gemini once you actually care about search quality.
"""

from __future__ import annotations

import hashlib
import re
from abc import ABC, abstractmethod
from functools import lru_cache

import numpy as np

from app.config import Settings, get_settings
from app.logging_config import get_logger

logger = get_logger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def l2_normalize(matrix: np.ndarray) -> np.ndarray:
    """L2-normalize rows so dot product equals cosine similarity."""

    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return matrix / norms


class Embedder(ABC):
    """Abstract embedding provider."""

    name: str = "base"

    def __init__(self, dim: int) -> None:
        self.dim = dim

    @abstractmethod
    def embed(self, texts: list[str]) -> np.ndarray:
        """Return an ``(len(texts), dim)`` float32, L2-normalized matrix."""

    def embed_one(self, text: str) -> np.ndarray:
        return self.embed([text])[0]


class HashingEmbedder(Embedder):
    """The "no dependencies, no API key" embedder. Hashes words + their
    character trigrams into fixed-size signed buckets (classic feature
    hashing trick). It's basically a fuzzy bag-of-words - catches lexical
    overlap and typos reasonably well, doesn't understand meaning at all.
    Good enough for demos, not a real semantic search replacement.
    """

    name = "hashing"

    def _embed_single(self, text: str) -> np.ndarray:
        # md5 here purely for the hash distribution, not for anything security
        # related - don't let a scanner flag this as a "weak crypto" issue
        vec = np.zeros(self.dim, dtype=np.float32)
        tokens = _tokenize(text)
        for token in tokens:
            features = [token]
            padded = f"#{token}#"
            features.extend(padded[i : i + 3] for i in range(len(padded) - 2))
            for feature in features:
                digest = hashlib.md5(feature.encode("utf-8")).digest()
                bucket = int.from_bytes(digest[:4], "little") % self.dim
                sign = 1.0 if digest[4] & 1 else -1.0
                vec[bucket] += sign
        return vec

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        matrix = np.vstack([self._embed_single(t) for t in texts])
        return l2_normalize(matrix).astype(np.float32)


class SentenceTransformerEmbedder(Embedder):
    """Wrapper around a ``sentence-transformers`` model (optional dependency)."""

    name = "sentence-transformers"

    def __init__(self, model_name: str) -> None:
        from sentence_transformers import SentenceTransformer

        self._model = SentenceTransformer(model_name)
        dim = int(self._model.get_sentence_embedding_dimension())
        super().__init__(dim=dim)

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        vectors = self._model.encode(
            texts, convert_to_numpy=True, normalize_embeddings=True
        )
        return vectors.astype(np.float32)


class GeminiEmbedder(Embedder):
    """Google Gemini embeddings (optional, requires ``GEMINI_API_KEY``)."""

    name = "gemini"

    def __init__(self, api_key: str, model: str, dim: int) -> None:
        import google.generativeai as genai

        genai.configure(api_key=api_key)
        self._genai = genai
        self._model = model
        super().__init__(dim=dim)

    def embed(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        vectors: list[list[float]] = []
        for text in texts:
            result = self._genai.embed_content(model=self._model, content=text)
            vectors.append(result["embedding"])
        matrix = np.asarray(vectors, dtype=np.float32)
        return l2_normalize(matrix).astype(np.float32)


def _build_embedder(settings: Settings) -> Embedder:
    provider = settings.embedding_provider
    if provider == "sentence-transformers":
        try:
            return SentenceTransformerEmbedder(settings.sentence_transformer_model)
        except Exception as exc:  # noqa: BLE001 - fall back gracefully
            logger.warning(
                "sentence-transformers unavailable (%s); falling back to hashing", exc
            )
    elif provider == "gemini":
        if settings.gemini_api_key:
            try:
                return GeminiEmbedder(
                    settings.gemini_api_key,
                    settings.gemini_embedding_model,
                    settings.embedding_dim,
                )
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Gemini embeddings unavailable (%s); falling back to hashing", exc
                )
        else:
            logger.warning("GEMINI_API_KEY missing; falling back to hashing embedder")
    return HashingEmbedder(dim=settings.embedding_dim)


@lru_cache
def get_embedder() -> Embedder:
    """Cached so we don't reload a sentence-transformers model on every request."""

    return _build_embedder(get_settings())
