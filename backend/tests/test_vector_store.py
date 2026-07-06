import numpy as np

from app.services.rag.embeddings import l2_normalize
from app.services.rag.vector_store import VectorStore


def _random_normalized(n: int, dim: int, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return l2_normalize(rng.standard_normal((n, dim)).astype(np.float32))


def test_add_and_len():
    store = VectorStore(dim=16)
    store.add(_random_normalized(5, 16))
    assert len(store) == 5


def test_search_returns_self_first():
    vectors = _random_normalized(10, 16)
    store = VectorStore(dim=16)
    store.add(vectors)
    hits = store.search(vectors[3], top_k=3)
    assert hits[0][0] == 3
    assert hits[0][1] > 0.99


def test_search_empty():
    store = VectorStore(dim=16)
    assert store.search(np.zeros(16, dtype=np.float32), top_k=5) == []


def test_persistence_roundtrip(tmp_path):
    vectors = _random_normalized(7, 16)
    store = VectorStore(dim=16)
    store.add(vectors)
    path = tmp_path / "vectors.npy"
    store.save(path)

    loaded = VectorStore.load(path, dim=16)
    assert len(loaded) == 7
    hits = loaded.search(vectors[2], top_k=1)
    assert hits[0][0] == 2
