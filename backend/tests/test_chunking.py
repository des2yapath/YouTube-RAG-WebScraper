import pytest

from app.services.rag.chunking import chunk_segments, chunk_text
from app.services.youtube.transcripts import TranscriptSegment


def _segments(n: int, words_per: int = 10) -> list[TranscriptSegment]:
    return [
        TranscriptSegment(
            text=" ".join([f"word{i}{j}" for j in range(words_per)]),
            start=float(i * 5),
            duration=5.0,
        )
        for i in range(n)
    ]


def test_chunk_segments_basic():
    chunks = chunk_segments(_segments(20), chunk_size=200, chunk_overlap=20)
    assert len(chunks) > 1
    assert all(c.text for c in chunks)
    # chunks should respect rough size limit (allow overlap slack)
    assert all(len(c.text) <= 400 for c in chunks)


def test_chunk_segments_keeps_start_times():
    chunks = chunk_segments(_segments(20), chunk_size=200, chunk_overlap=0)
    assert chunks[0].start == 0.0
    assert chunks[1].start >= chunks[0].start


def test_chunk_segments_overlap_carries_context():
    chunks = chunk_segments(_segments(10), chunk_size=150, chunk_overlap=30)
    assert len(chunks) >= 2


def test_chunk_text_single():
    chunks = chunk_text("hello world " * 100, chunk_size=200, chunk_overlap=20)
    assert chunks
    assert chunks[0].start == 0.0


def test_invalid_overlap():
    with pytest.raises(ValueError):
        chunk_segments(_segments(2), chunk_size=100, chunk_overlap=100)


def test_invalid_chunk_size():
    with pytest.raises(ValueError):
        chunk_segments(_segments(2), chunk_size=0)


def test_empty_segments():
    assert chunk_segments([]) == []
