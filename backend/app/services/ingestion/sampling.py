"""Sampling guard for repetitive lists (DECISIONS §4)."""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Sequence
from typing import Protocol, TypeVar

MAX_LIST_UNITS_PER_INTRO = 3


class _HasList(Protocol):
    document_id: str
    is_list_unit: bool
    list_intro: str | None


T = TypeVar("T", bound=_HasList)


def cap_list_units(
    sentences: Sequence[T], rng: random.Random, max_per_intro: int = MAX_LIST_UNITS_PER_INTRO
) -> list[T]:
    """Keep at most `max_per_intro` list units per (document, introductory phrase), picked at random.

    Nothing is deleted anywhere: the units left out simply do not join the sample. Non-list
    sentences are returned untouched, in their original order. Pass only non-noise sentences.
    """
    groups: dict[tuple[str, str], list[int]] = defaultdict(list)
    for i, s in enumerate(sentences):
        if s.is_list_unit and s.list_intro:
            groups[(s.document_id, s.list_intro)].append(i)
    left_out: set[int] = set()
    for indexes in groups.values():
        if len(indexes) > max_per_intro:
            keep = set(rng.sample(indexes, max_per_intro))
            left_out.update(i for i in indexes if i not in keep)
    return [s for i, s in enumerate(sentences) if i not in left_out]
