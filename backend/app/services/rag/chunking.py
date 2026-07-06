"""Splits transcripts into overlapping chunks small enough to embed and
retrieve individually. Nothing fancy - just a sliding window over the
concatenated segment text.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.services.youtube.transcripts import TranscriptSegment


@dataclass(slots=True)
class Chunk:
    text: str
    start: float
    end: float


def chunk_segments(
    segments: list[TranscriptSegment],
    chunk_size: int = 900,
    chunk_overlap: int = 150,
) -> list[Chunk]:
    """Groups consecutive segments into chunks of roughly chunk_size chars.

    Keeps the start time of the first segment in each chunk so we can link
    back to the right timestamp in the video. Overlap just means we carry
    the tail of one chunk into the start of the next - stops us from cutting
    a sentence in half right at a chunk boundary and losing the context.
    """

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be in [0, chunk_size)")

    chunks: list[Chunk] = []
    buffer: list[str] = []
    buffer_len = 0
    start_time: float | None = None
    end_time: float = 0.0

    def flush() -> None:
        nonlocal buffer, buffer_len, start_time
        if not buffer:
            return
        text = " ".join(buffer).strip()
        if text:
            chunks.append(Chunk(text=text, start=start_time or 0.0, end=end_time))
        # carry overlap into the next buffer
        if chunk_overlap and text:
            tail = text[-chunk_overlap:]
            buffer = [tail]
            buffer_len = len(tail)
        else:
            buffer = []
            buffer_len = 0
        start_time = None

    for seg in segments:
        if start_time is None:
            start_time = seg.start
        buffer.append(seg.text)
        buffer_len += len(seg.text) + 1
        end_time = seg.start + seg.duration
        if buffer_len >= chunk_size:
            flush()

    # final flush without leaving a dangling overlap-only chunk
    if buffer:
        text = " ".join(buffer).strip()
        if text and (not chunks or chunks[-1].text != text):
            chunks.append(Chunk(text=text, start=start_time or 0.0, end=end_time))

    return chunks


def chunk_text(
    text: str, chunk_size: int = 900, chunk_overlap: int = 150
) -> list[Chunk]:
    """Chunk a plain string with no timing info, e.g. a video description.

    TODO: this is a bit of a hack - wrapping the whole string in a single
    fake TranscriptSegment just to reuse chunk_segments. Works fine, just
    feels like it should be its own thing.
    """

    segment = TranscriptSegment(text=text, start=0.0, duration=0.0)
    return chunk_segments([segment], chunk_size=chunk_size, chunk_overlap=chunk_overlap)
