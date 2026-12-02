"""Chunks for Gemini and RAG (DECISIONS §2): consecutive sentences, ~800–1,200 chars,
overlapping by one sentence."""

from __future__ import annotations

from dataclasses import dataclass

from .segmentation import Unit

MIN_CHARS = 800
MAX_CHARS = 1200


@dataclass(frozen=True)
class ChunkSpec:
    text: str
    sentence_start: int  # ordinal of the first sentence (inclusive)
    sentence_end: int  # ordinal of the last sentence (inclusive)
    page_start: int
    page_end: int
    section_title: str | None = None  # title of its first new sentence (not the overlap one)


def build_chunks(units: list[Unit], min_chars: int = MIN_CHARS, max_chars: int = MAX_CHARS) -> list[ChunkSpec]:
    n = len(units)
    chunks: list[ChunkSpec] = []
    start = 0
    first_new = 0  # index of the first sentence not already covered by the previous chunk
    while start < n:
        end = start
        length = len(units[start].text)
        while end + 1 < n:
            add = len(units[end + 1].text) + 1
            has_new = end >= first_new
            if has_new and length >= min_chars and length + add > max_chars:
                break
            length += add
            end += 1
        window = units[start : end + 1]
        chunks.append(
            ChunkSpec(
                text=" ".join(u.text for u in window),
                sentence_start=start,
                sentence_end=end,
                page_start=min(u.page for u in window),
                page_end=max(u.page for u in window),
                section_title=units[min(first_new, end)].section_title,
            )
        )
        if end >= n - 1:
            break
        first_new = end + 1
        start = end if end > start else end + 1  # overlap: the last sentence opens the next chunk
    return chunks
