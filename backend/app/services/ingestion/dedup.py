"""Exact-duplicate removal before any sampling (DECISIONS §4).

Two sentences are the same when their text matches after lowercasing, removing accents and
collapsing whitespace. Nothing is deleted anywhere: duplicates just stay out of the dataset.
"""

from __future__ import annotations

import unicodedata
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import TypeVar

T = TypeVar("T")

# When the same text appears in several splits, the first split in this list keeps it.
SPLIT_PRIORITY = {"test_in": 0, "test_out": 1, "train": 2}


def normalize_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(stripped.split())


@dataclass
class DedupReport:
    groups: int = 0  # texts that appear more than once
    removed: int = 0  # extra copies left out
    # (kept document, dropped document) -> copies dropped
    by_documents: dict[tuple[str, str], int] = field(default_factory=lambda: defaultdict(int))
    removed_from_train_by_test: int = 0  # train copies dropped because a test split has the text


def dedup(
    sentences: Sequence[T],
    *,
    key: Callable[[T], str],
    split_of: Callable[[T], str],
    document_of: Callable[[T], str],
) -> tuple[list[T], DedupReport]:
    """Keep one sentence per normalized text; test splits win over train, then input order.

    `sentences` must come in a stable order (document, ordinal) so the kept copy is reproducible.
    """
    groups: dict[str, list[int]] = defaultdict(list)
    for i, s in enumerate(sentences):
        groups[normalize_text(key(s))].append(i)

    report = DedupReport()
    dropped: set[int] = set()
    for indexes in groups.values():
        if len(indexes) == 1:
            continue
        report.groups += 1
        keep = min(indexes, key=lambda i: (SPLIT_PRIORITY[split_of(sentences[i])], i))
        for i in indexes:
            if i == keep:
                continue
            dropped.add(i)
            report.removed += 1
            report.by_documents[(document_of(sentences[keep]), document_of(sentences[i]))] += 1
            if split_of(sentences[keep]) != "train" and split_of(sentences[i]) == "train":
                report.removed_from_train_by_test += 1
    return [s for i, s in enumerate(sentences) if i not in dropped], report
