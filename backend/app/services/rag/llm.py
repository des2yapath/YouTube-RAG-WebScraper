"""Turns retrieved chunks into an actual answer.

ExtractiveLLM is the no-key fallback - just stitches together the top
passages, doesn't "generate" anything really. GeminiLLM does real generation
if you've got a key. Kept the extractive one as a fallback inside GeminiLLM
too, so a flaky Gemini call degrades instead of 500ing.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from functools import lru_cache

from app.config import Settings, get_settings
from app.logging_config import get_logger
from app.schemas.models import Source
from app.services.youtube.utils import format_timestamp

logger = get_logger(__name__)

SYSTEM_PROMPT = (
    "You are a helpful assistant that answers questions strictly using the "
    "provided YouTube transcript excerpts. Cite the video titles you used. If "
    "the excerpts do not contain the answer, say so plainly."
)


def build_context(sources: list[Source]) -> str:
    blocks: list[str] = []
    for i, src in enumerate(sources, start=1):
        stamp = format_timestamp(src.start)
        location = f" [{stamp}]" if stamp else ""
        blocks.append(f"[{i}] {src.title}{location}\n{src.chunk_text}")
    return "\n\n".join(blocks)


class LLMClient(ABC):
    name: str = "base"

    @abstractmethod
    def answer(self, question: str, sources: list[Source]) -> str: ...


class ExtractiveLLM(LLMClient):
    """Compose an answer from the retrieved passages without an external model."""

    name = "extractive"

    def answer(self, question: str, sources: list[Source]) -> str:
        if not sources:
            return (
                "I couldn't find anything relevant in the indexed transcripts to "
                "answer that question."
            )
        lines = [
            "Based on the indexed transcripts, here are the most relevant passages:",
            "",
        ]
        for i, src in enumerate(sources, start=1):
            stamp = format_timestamp(src.start)
            ref = f" (at {stamp})" if stamp else ""
            snippet = src.chunk_text.strip()
            if len(snippet) > 500:
                snippet = snippet[:500].rsplit(" ", 1)[0] + "…"
            lines.append(f"{i}. {src.title}{ref}: {snippet}")
        return "\n".join(lines)


class GeminiLLM(LLMClient):
    name = "gemini"

    def __init__(self, api_key: str, model: str) -> None:
        import google.generativeai as genai

        genai.configure(api_key=api_key)
        self._model = genai.GenerativeModel(model)
        self._fallback = ExtractiveLLM()

    def answer(self, question: str, sources: list[Source]) -> str:
        if not sources:
            return (
                "I couldn't find anything relevant in the indexed transcripts to "
                "answer that question."
            )
        context = build_context(sources)
        prompt = (
            f"{SYSTEM_PROMPT}\n\nTranscript excerpts:\n{context}\n\n"
            f"Question: {question}\n\nAnswer:"
        )
        try:
            response = self._model.generate_content(prompt)
            text = (response.text or "").strip()
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Gemini generation failed (%s); using extractive answer", exc
            )
            return self._fallback.answer(question, sources)
        return text or self._fallback.answer(question, sources)


def _build_llm(settings: Settings) -> LLMClient:
    if settings.llm_provider == "gemini":
        if settings.gemini_api_key:
            try:
                return GeminiLLM(settings.gemini_api_key, settings.gemini_model)
            except Exception as exc:  # noqa: BLE001
                logger.warning(
                    "Gemini LLM unavailable (%s); using extractive answerer", exc
                )
        else:
            logger.warning("GEMINI_API_KEY missing; using extractive answerer")
    return ExtractiveLLM()


@lru_cache
def get_llm() -> LLMClient:
    return _build_llm(get_settings())
