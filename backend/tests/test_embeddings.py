import numpy as np

from app.services.rag.embeddings import HashingEmbedder, l2_normalize


def test_embed_shape_and_norm(embedder: HashingEmbedder):
    vecs = embedder.embed(["hello world", "another sentence here"])
    assert vecs.shape == (2, 128)
    norms = np.linalg.norm(vecs, axis=1)
    assert np.allclose(norms, 1.0, atol=1e-5)


def test_embed_deterministic(embedder: HashingEmbedder):
    a = embedder.embed_one("the quick brown fox")
    b = embedder.embed_one("the quick brown fox")
    assert np.allclose(a, b)


def test_similar_texts_more_similar(embedder: HashingEmbedder):
    base = embedder.embed_one("machine learning neural networks")
    similar = embedder.embed_one("neural networks and machine learning")
    different = embedder.embed_one("cooking pasta with tomato sauce")
    assert float(base @ similar) > float(base @ different)


def test_empty_embed(embedder: HashingEmbedder):
    assert embedder.embed([]).shape == (0, 128)


def test_l2_normalize_handles_zero_rows():
    matrix = np.zeros((2, 4), dtype=np.float32)
    out = l2_normalize(matrix)
    assert not np.isnan(out).any()
