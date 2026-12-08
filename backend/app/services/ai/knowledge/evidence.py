"""Evidence verification (DECISIONS §7): a quote must exist in the chunk it claims to come from.

Both sides are normalized (lowercase, no accents, collapsed spaces) and compared with rapidfuzz's partial ratio,
so small extraction differences pass but invented or paraphrased quotes do not."""

from __future__ import annotations

from collections.abc import Sequence

from rapidfuzz import fuzz

from app.services.ingestion.dedup import normalize_text

QUOTE_THRESHOLD = 0.9
MIN_QUOTE_CHARS = 4  # shorter quotes match almost anything


def quote_similarity(quote: str, chunk_text: str) -> float:
    """How well the quote is found in the chunk, in [0, 1]: 1.0 when it appears literally (after normalizing)."""
    q, t = normalize_text(quote), normalize_text(chunk_text)
    if len(q) < MIN_QUOTE_CHARS or not t:
        return 0.0
    if q in t:
        return 1.0
    return fuzz.partial_ratio(q, t) / 100


def verify_quote(quote: str, chunk_text: str, threshold: float = QUOTE_THRESHOLD) -> bool:
    return quote_similarity(quote, chunk_text) >= threshold


def quote_page(quote: str, sentences: Sequence[tuple[str, int]], default: int) -> int:
    """Page of the sentence of the chunk that best contains the quote (a chunk can span two pages)."""
    q = normalize_text(quote)
    best_page, best_score = default, -1.0
    for text, page in sentences:
        score = fuzz.partial_ratio(q, normalize_text(text))
        if score > best_score:
            best_page, best_score = page, score
    return best_page
