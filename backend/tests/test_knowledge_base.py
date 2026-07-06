from app.config import Settings
from app.schemas.models import VideoMetadata
from app.services.rag.chunking import chunk_text
from app.services.rag.embeddings import HashingEmbedder


def _settings(tmp_path) -> Settings:
    return Settings(data_dir=tmp_path / "data", embedding_dim=128, environment="test")


def _video(video_id: str = "vid0001abcd") -> VideoMetadata:
    return VideoMetadata(
        video_id=video_id,
        title="Intro to Vector Databases",
        url=f"https://www.youtube.com/watch?v={video_id}",
        channel="Test Channel",
    )


def test_add_search_persist_roundtrip(tmp_path):
    from app.services.rag.knowledge_base import KnowledgeBase

    settings = _settings(tmp_path)
    embedder = HashingEmbedder(dim=128)
    kb = KnowledgeBase("kb-test", settings.data_dir, embedder)

    text = (
        "A vector database stores embeddings and supports similarity search. "
        "FAISS is a popular library for nearest neighbour search. "
    ) * 10
    kb.add_video(_video(), chunk_text(text, chunk_size=200, chunk_overlap=20))
    kb.persist()

    assert kb.exists()

    reloaded = KnowledgeBase.load("kb-test", settings=settings, embedder=embedder)
    assert len(reloaded.chunks) == len(kb.chunks)
    assert reloaded.info().video_count == 1

    sources = reloaded.search("similarity search nearest neighbour", top_k=3)
    assert sources
    assert sources[0].video_id == "vid0001abcd"


def test_search_empty_kb(tmp_path):
    from app.services.rag.knowledge_base import KnowledgeBase

    settings = _settings(tmp_path)
    kb = KnowledgeBase("empty", settings.data_dir, HashingEmbedder(dim=128))
    assert kb.search("anything") == []


def test_add_video_without_transcript(tmp_path):
    from app.services.rag.knowledge_base import KnowledgeBase

    settings = _settings(tmp_path)
    kb = KnowledgeBase("kb-meta", settings.data_dir, HashingEmbedder(dim=128))
    added = kb.add_video(_video(), [])
    assert added == 0
    assert kb.info().video_count == 1
    assert kb.info().chunk_count == 0
