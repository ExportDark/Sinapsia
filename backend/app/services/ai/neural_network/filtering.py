"""Chunk-level filter: which chunks go to Gemini (DECISIONS §3, day 3 decisions).

A chunk goes to the LLM when at least one of its sentences is neither noise nor OTHER with probability >= the
threshold. It is skipped (`sent_to_llm = false`) only when all of them are. The threshold starts at 0.8 and rises
in steps of 0.05 until the leakage (chunks with a useful, labeled sentence that would be skipped, over the chunks
with one) is at most 2 %."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

START_THRESHOLD = 0.8
STEP = 0.05
MAX_LEAKAGE = 0.02


@dataclass
class ChunkView:
    """What the filter needs from one chunk: per sentence, noise flag, P(OTHER) and whether it is useful.

    `useful` is the ground truth, known only for labeled sentences: a label different from OTHER."""

    noise: np.ndarray  # bool
    p_other: np.ndarray  # float
    useful: np.ndarray  # bool


def sentence_skippable(noise: bool, p_other: float, threshold: float) -> bool:
    return bool(noise) or p_other >= threshold


def chunk_goes_to_llm(noise: Sequence[bool], p_other: Sequence[float], threshold: float) -> bool:
    """False only if every sentence is noise or OTHER with probability >= `threshold`."""
    if threshold <= 0.5:
        raise ValueError("the threshold must be above 0.5 so that 'OTHER with p >= t' means OTHER is the top class")
    return not all(sentence_skippable(n, p, threshold) for n, p in zip(noise, p_other, strict=True))


def simulate(chunks: Sequence[ChunkView], threshold: float) -> dict:
    skipped = np.array([not chunk_goes_to_llm(c.noise, c.p_other, threshold) for c in chunks], dtype=bool)
    with_useful = np.array([bool(c.useful.any()) for c in chunks], dtype=bool)
    lost = int((skipped & with_useful).sum())
    return {
        "threshold": round(float(threshold), 2),
        "chunks": len(chunks),
        "skipped": int(skipped.sum()),
        "saved": float(skipped.mean()) if len(chunks) else 0.0,
        "chunks_with_useful": int(with_useful.sum()),
        "lost": lost,
        "leakage": lost / int(with_useful.sum()) if with_useful.any() else 0.0,
    }


def find_threshold(
    chunks: Sequence[ChunkView], start: float = START_THRESHOLD, step: float = STEP, max_leakage: float = MAX_LEAKAGE
) -> tuple[dict, list[dict]]:
    """The first threshold (from `start`, stepping up) whose leakage is within `max_leakage`, and every step tried.

    If none qualifies before 1.0, the last step tried is returned (nothing is skipped by then: p >= 1.0 is rare)."""
    tried = []
    k = 0
    while True:
        threshold = round(start + k * step, 2)  # no accumulated float error: 0.85 is exactly 0.85
        result = simulate(chunks, threshold)
        tried.append(result)
        if result["leakage"] <= max_leakage or threshold + step > 1.0 + 1e-9:
            return result, tried
        k += 1
