"""Evidence verification (DECISIONS §7): a quote must exist in the chunk it claims to come from.

Both sides are normalized (lowercase, no accents, collapsed spaces) and compared with rapidfuzz's partial ratio,
so small extraction differences pass but invented or paraphrased quotes do not."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from rapidfuzz import fuzz

from app.services.ingestion.dedup import normalize_text

QUOTE_THRESHOLD = 0.9
MIN_QUOTE_CHARS = 8  # shorter quotes ("plazo", "deberá") match almost anything (real ones are 15+)
NEAR_LITERAL = 99.5  # above this a difference is a typo of one character in a long quote
NEGATIONS = frozenset(
    {"no", "ni", "sin", "nunca", "jamas", "salvo", "excepto", "tampoco", "nadie", "ningun", "ninguna"}
)


def _negations(words: str | list[str]) -> list[str]:
    return [w for w in (words.split() if isinstance(words, str) else words) if w in NEGATIONS]


def quote_similarity(quote: str, chunk_text: str) -> float:
    """How well the quote is found in the chunk, in [0, 1]: 1.0 when it appears literally (after normalizing).

    A fuzzy match must not flip the meaning: if the part of the chunk it lands on has other negations than the
    quote ("podrá subarrendar" vs "no podrá subarrendar"), it does not count. A quote longer than the chunk cannot
    be inside it (partial matching would otherwise give 1.0 to the chunk plus invented text)."""
    q, t = normalize_text(quote), normalize_text(chunk_text)
    if len(q) < MIN_QUOTE_CHARS or not t or len(q) > len(t):
        return 0.0
    if q in t:
        return 1.0
    alignment = fuzz.partial_ratio_alignment(q, t)
    if alignment is None:
        return 0.0
    if alignment.score >= NEAR_LITERAL:  # a typo, not a different sentence
        return alignment.score / 100
    start, end = alignment.dest_start, alignment.dest_end
    # core: the matched text widened to whole words, plus the word just before it ("no" right before the match)
    core_start = t.rfind(" ", 0, start) + 1 if start > 0 else 0
    cut = t.find(" ", end)
    core = t[core_start : cut if cut != -1 else len(t)].split()
    core = t[:core_start].split()[-1:] + core
    # wide: room for the quote's own length, since an approximate match can land a little short
    slack = max(0, len(q) - (end - start)) + 12
    wide = t[max(0, start - slack) : end + slack].split()
    quote_neg, core_neg, wide_neg = Counter(_negations(q)), Counter(_negations(core)), Counter(_negations(wide))
    if core_neg - quote_neg or quote_neg - wide_neg:  # a negation the quote dropped, or one it invented
        return 0.0
    return alignment.score / 100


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
