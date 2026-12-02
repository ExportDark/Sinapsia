from __future__ import annotations

from dataclasses import dataclass

from app.services.ingestion.dedup import dedup, normalize_text


@dataclass
class S:
    text: str
    split: str
    doc: str


def run(items: list[S]):
    return dedup(items, key=lambda s: s.text, split_of=lambda s: s.split, document_of=lambda s: s.doc)


def test_normalize_ignores_case_accents_and_spacing() -> None:
    assert normalize_text("  El  Comité\n analizará ") == normalize_text("el comite analizara")


def test_keeps_first_copy_in_train() -> None:
    kept, report = run([S("Texto uno.", "train", "a"), S("texto  UNO.", "train", "b"), S("Otro.", "train", "a")])
    assert [s.doc for s in kept] == ["a", "a"]
    assert report.groups == 1 and report.removed == 1 and report.removed_from_train_by_test == 0
    assert report.by_documents == {("a", "b"): 1}


def test_test_copy_wins_over_train_even_if_train_comes_first() -> None:
    kept, report = run(
        [S("Mismo texto.", "train", "t"), S("mismo texto.", "test_out", "x"), S("MISMO texto.", "test_in", "r")]
    )
    assert [(s.split, s.doc) for s in kept] == [("test_in", "r")]
    assert report.groups == 1 and report.removed == 2 and report.removed_from_train_by_test == 1
