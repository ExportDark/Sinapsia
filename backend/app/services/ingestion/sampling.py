"""Sampling guard for repetitive lists (DECISIONS §4)."""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Collection, Sequence
from typing import Protocol, TypeVar

MAX_LIST_UNITS_PER_INTRO = 3


class _HasList(Protocol):
    id: str
    document_id: str
    is_list_unit: bool
    list_intro: str | None


T = TypeVar("T", bound=_HasList)


def _list_groups(sentences: Sequence[T]) -> dict[tuple[str, str], list[int]]:
    groups: dict[tuple[str, str], list[int]] = defaultdict(list)
    for i, s in enumerate(sentences):
        if s.is_list_unit and s.list_intro:
            groups[(s.document_id, s.list_intro)].append(i)
    return groups


def cap_list_units(
    sentences: Sequence[T], rng: random.Random, max_per_intro: int = MAX_LIST_UNITS_PER_INTRO
) -> list[T]:
    """Keep at most `max_per_intro` list units per (document, introductory phrase), picked at random.

    Nothing is deleted anywhere: the units left out simply do not join the sample. Non-list
    sentences are returned untouched, in their original order. Pass only non-noise sentences.
    """
    left_out: set[int] = set()
    for indexes in _list_groups(sentences).values():
        if len(indexes) > max_per_intro:
            keep = set(rng.sample(indexes, max_per_intro))
            left_out.update(i for i in indexes if i not in keep)
    return [s for i, s in enumerate(sentences) if i not in left_out]


def cap_list_units_stable(
    sentences: Sequence[T], seed: int, prefer: Collection[str] = (), max_per_intro: int = MAX_LIST_UNITS_PER_INTRO
) -> list[T]:
    """Same cap as `cap_list_units`, but stable when documents are added (DECISIONS §4).

    Each group draws with its own generator (seed + document + introduction), not a shared one, and the
    units whose `id` is in `prefer` (already labeled) are kept first. So the draw of one document never
    depends on the others, and a unit that was labeled stays in the sample."""
    left_out: set[int] = set()
    for (document_id, intro), indexes in _list_groups(sentences).items():
        if len(indexes) <= max_per_intro:
            continue
        preferred = [i for i in indexes if sentences[i].id in prefer]
        rest = [i for i in indexes if sentences[i].id not in prefer]
        rng = random.Random(f"{seed}|{document_id}|{intro}")
        keep = set(preferred[:max_per_intro])
        keep.update(rng.sample(rest, min(max_per_intro - len(keep), len(rest))))
        left_out.update(i for i in indexes if i not in keep)
    return [s for i, s in enumerate(sentences) if i not in left_out]
