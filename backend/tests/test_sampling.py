"""cap_list_units: at most 3 list units per introductory phrase (DECISIONS §4)."""

import random
from dataclasses import dataclass

from app.services.ingestion.sampling import cap_list_units


@dataclass(frozen=True)
class S:
    id: int
    document_id: str = "doc"
    is_list_unit: bool = False
    list_intro: str | None = None


def _list(n: int, intro: str, doc: str = "doc", start: int = 0) -> list[S]:
    return [S(start + i, doc, True, intro) for i in range(n)]


def test_repetitive_list_is_capped_at_three_and_the_rest_is_only_left_out() -> None:
    items = _list(255, "la celebración de acuerdos con:")
    original = list(items)
    kept = cap_list_units(items, random.Random(42))
    assert len(kept) == 3 and set(kept) <= set(items)
    assert items == original  # nothing is removed from the input


def test_selection_is_reproducible_with_the_same_seed_and_changes_with_another() -> None:
    items = _list(50, "con:")
    assert cap_list_units(items, random.Random(42)) == cap_list_units(items, random.Random(42))
    assert cap_list_units(items, random.Random(1)) != cap_list_units(items, random.Random(2))


def test_each_introduction_and_each_document_gets_its_own_quota() -> None:
    items = (
        _list(5, "intro A:")
        + _list(5, "intro B:", start=10)
        + _list(5, "intro A:", doc="other", start=20)
        + _list(2, "intro C:", start=30)
    )
    kept = cap_list_units(items, random.Random(42))
    assert len(kept) == 3 + 3 + 3 + 2


def test_plain_sentences_and_order_are_untouched() -> None:
    plain = [S(100 + i) for i in range(4)]
    items = [plain[0], *_list(10, "con:"), plain[1], plain[2], plain[3]]
    kept = cap_list_units(items, random.Random(42))
    assert [s for s in kept if not s.is_list_unit] == plain
    assert kept == sorted(kept, key=items.index)  # original order preserved


# --- stable version (DECISIONS §4): adding documents never changes another document's draw

from app.services.ingestion.sampling import cap_list_units_stable  # noqa: E402


def test_stable_cap_keeps_the_labeled_units_first_and_is_reproducible() -> None:
    items = _list(40, "con:")
    labeled = {items[30].id, items[7].id}
    kept = cap_list_units_stable(items, 42, labeled)
    assert len(kept) == 3 and {items[30], items[7]} <= set(kept)
    assert kept == cap_list_units_stable(items, 42, labeled)


def test_stable_cap_draw_of_a_group_does_not_depend_on_other_documents() -> None:
    a = _list(40, "con:", doc="a")
    b = _list(40, "los siguientes:", doc="b", start=1000)
    only_a = cap_list_units_stable(a, 42)
    both = cap_list_units_stable(a + b, 42)
    assert [s for s in both if s.document_id == "a"] == only_a


def test_stable_cap_leaves_short_groups_and_other_sentences_alone() -> None:
    items = [S(0), *_list(3, "con:"), S(99)]
    assert cap_list_units_stable(items, 42) == items
