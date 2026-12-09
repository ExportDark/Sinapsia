"""Dataset builder pieces that must stay stable when the corpus grows (DECISIONS §4, day 3 audit)."""

import csv
import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_dataset as bd  # noqa: E402


@dataclass(frozen=True)
class Sent:
    id: str
    ordinal: int


def _doc(name: str, n: int) -> list[Sent]:
    return [Sent(f"{name}-{i}", i) for i in range(n)]


def test_sampling_takes_the_labeled_sentences_first_and_fills_the_rest() -> None:
    groups = {"a": _doc("a", 30), "b": _doc("b", 30)}
    labeled = {"a-3", "a-20", "b-11"}
    picked = bd.stratified_by_document(groups, 20, 42, labeled)  # type: ignore[arg-type]
    assert len(picked) == 20 and labeled <= {s.id for s in picked}
    assert picked == bd.stratified_by_document(groups, 20, 42, labeled)  # type: ignore[arg-type]


def test_a_new_document_moves_the_quotas_but_not_the_draw_of_the_others() -> None:
    old = {"a": _doc("a", 50), "b": _doc("b", 50)}
    first = bd.stratified_by_document(old, 40, 42)  # type: ignore[arg-type]
    labeled = {s.id for s in first}
    new = {**old, "c": _doc("c", 50)}
    second = bd.stratified_by_document(new, 40, 42, labeled)  # type: ignore[arg-type]
    quota = {d: sum(1 for s in second if s.id.startswith(d)) for d in new}
    assert sum(quota.values()) == 40 and all(q > 0 for q in quota.values())
    for d in ("a", "b"):  # what was labeled and still fits in the smaller quota stays
        kept = {s.id for s in second if s.id.startswith(d)}
        assert kept <= {s.id for s in first if s.id.startswith(d)}


def test_previous_reviews_are_read_back_by_id(tmp_path: Path) -> None:
    path = tmp_path / "test_review.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "split", "domain", "page", "text", "human_label", "notes"])
        w.writerow(["x-1", "test_in", "academic", 1, "texto", "RULE", "duda"])
        w.writerow(["x-2", "test_in", "academic", 1, "texto", "", ""])
    assert bd.previous_reviews(path) == {"x-1": ("RULE", "duda")}
    assert bd.previous_reviews(tmp_path / "missing.csv") == {}


def _unit(doc: str, ordinal: int, uid: str) -> "bd.Unit":
    return bd.Unit(uid, "Texto.", "train", "academic", doc, 1, None, ordinal)


def test_the_audit_changes_the_label_and_is_counted(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "audit_day3.jsonl").write_text(
        json.dumps({"id": "doc-0001", "old": "CONDITION", "new": "RULE", "reason": "r"}) + "\n", encoding="utf-8"
    )
    monkeypatch.setattr(bd, "labels_dir", lambda: tmp_path)
    monkeypatch.setattr(bd, "mining_candidates", lambda: [])
    units = [_unit("doc", 1, "u1"), _unit("doc", 2, "u2")]
    labels = {u.id: {"label": "CONDITION", "garbled": False} for u in units}
    parts = bd.assemble_real(units, labels, bd.random.Random(42))
    assert {r["id"]: r["label"] for r in parts["train"]} == {"doc-0001": "RULE", "doc-0002": "CONDITION"}
    assert parts["audit_changes"] == {("CONDITION", "RULE"): 1}


def test_the_day_3_and_day_7_audits_are_applied_together_and_never_overlap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def line(row_id: str, old: str, new: str) -> str:
        return json.dumps({"id": row_id, "old": old, "new": new, "reason": "r"}) + "\n"

    (tmp_path / "audit_day3.jsonl").write_text(line("doc-0001", "CONDITION", "RULE"), encoding="utf-8")
    (tmp_path / "audit_day7.jsonl").write_text(line("doc-0002", "OTHER", "PROCESS"), encoding="utf-8")
    monkeypatch.setattr(bd, "labels_dir", lambda: tmp_path)
    monkeypatch.setattr(bd, "mining_candidates", lambda: [])
    units = [_unit("doc", 1, "u1"), _unit("doc", 2, "u2")]
    labels = {"u1": {"label": "CONDITION", "garbled": False}, "u2": {"label": "OTHER", "garbled": False}}
    parts = bd.assemble_real(units, labels, bd.random.Random(42))
    assert {r["id"]: r["label"] for r in parts["train"]} == {"doc-0001": "RULE", "doc-0002": "PROCESS"}

    (tmp_path / "audit_day7.jsonl").write_text(line("doc-0001", "CONDITION", "PROCESS"), encoding="utf-8")
    with pytest.raises(SystemExit):
        bd.load_audit()


def test_the_audit_refuses_a_label_it_did_not_expect(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "audit_day3.jsonl").write_text(
        json.dumps({"id": "doc-0001", "old": "EXCEPTION", "new": "OTHER", "reason": "r"}) + "\n", encoding="utf-8"
    )
    monkeypatch.setattr(bd, "labels_dir", lambda: tmp_path)
    monkeypatch.setattr(bd, "mining_candidates", lambda: [])
    with pytest.raises(SystemExit):
        bd.assemble_real([_unit("doc", 1, "u1")], {"u1": {"label": "RULE", "garbled": False}}, bd.random.Random(42))


def test_the_audit_accepts_a_label_listed_as_also_seen(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    record = {"id": "doc-0001", "old": "EXCEPTION", "also_seen": ["RULE"], "new": "OTHER", "reason": "r"}
    (tmp_path / "audit_day3.jsonl").write_text(json.dumps(record) + "\n", encoding="utf-8")
    monkeypatch.setattr(bd, "labels_dir", lambda: tmp_path)
    monkeypatch.setattr(bd, "mining_candidates", lambda: [])
    parts = bd.assemble_real([_unit("doc", 1, "u1")], {"u1": {"label": "RULE", "garbled": False}}, bd.random.Random(42))
    assert [r["label"] for r in parts["train"]] == ["OTHER"]


def test_a_mined_label_covers_a_sentence_that_later_joined_the_real_sample(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "claude_mined_labels.jsonl").write_text(
        json.dumps({"key": "u1", "label": "CONDITION", "garbled": False}) + "\n"
        + json.dumps({"key": "u2", "label": "RULE", "garbled": False}) + "\n",
        encoding="utf-8",
    )  # fmt: skip
    (tmp_path / "claude_real_labels.jsonl").write_text(
        json.dumps({"key": "u2", "label": "PROCESS", "garbled": False}) + "\n", encoding="utf-8"
    )
    monkeypatch.setattr(bd, "labels_dir", lambda: tmp_path)
    monkeypatch.setattr(bd, "plan_real", lambda session: ([_unit("doc", 1, "u1")], None, None))
    monkeypatch.setattr(bd, "create_db_engine", lambda: None)
    monkeypatch.setattr(bd, "Session", lambda engine: __import__("contextlib").nullcontext())
    _, labels = bd.load_real_labels()
    assert labels["u1"]["label"] == "CONDITION"  # only in the mined file
    assert labels["u2"]["label"] == "PROCESS"  # the newer real label wins


def _train_rows(n: int = 40) -> list[dict]:
    labels = ["RULE", "OTHER", "PROCESS", "CONDITION"]
    return [
        {"id": f"d-{i:04d}", "text": f"Oración {i}.", "label": labels[i % 4], "domain": "x", "page": "1"}
        for i in range(n)
    ]


def test_train_review_picks_uncertain_sentences_without_audited_ones() -> None:
    import numpy as np

    rows = _train_rows(400)
    for i in range(20):  # twenty doubtful CONDITION sentences
        rows[i]["label"] = "CONDITION"
    probs = np.full((400, 5), 0.01)
    classes = bd.CLASSES
    for i, r in enumerate(rows):
        a = classes.index(r["label"])
        b = classes.index("RULE" if r["label"] != "RULE" else "OTHER")
        probs[i, a] = 0.5 if i < 20 else 0.9
        probs[i, b] = 0.45 if i < 20 else 0.01
    picked = bd.pick_train_review(rows, probs, {"d-0000"}, bd.random.Random(42))
    ids = [r["id"] for r in picked]
    assert len(ids) == len(set(ids)) and "d-0000" not in ids
    assert picked == bd.pick_train_review(rows, probs, {"d-0000"}, bd.random.Random(42))
    assert {f"d-{i:04d}" for i in range(1, 20)} <= set(ids)  # the doubtful ones always make it


def test_train_review_round_trips_and_only_changed_labels_become_audit_records() -> None:
    rows = _train_rows(4)
    text = bd.render_train_review(rows)
    entries = text.split("\n---\n", 1)[1]  # blind: no class name after the guide
    assert "Etiqueta: \n" in entries and not any(c in entries for c in bd.CLASSES)
    filled = text.replace("Etiqueta: \nNota: \n", "Etiqueta: RULE\nNota: x\n", 2).replace(
        "Etiqueta: \nNota: \n", "Etiqueta: other\nNota: \n"
    )
    human = bd.parse_train_review(filled)
    assert [v[0] for v in human.values()] == ["RULE", "RULE", "OTHER", "OTHER"]
    records = bd.audit_from_review({r["id"]: r for r in rows}, human, set())
    assert [(r["id"], r["old"], r["new"]) for r in records] == [
        ("d-0001", "OTHER", "RULE"),
        ("d-0002", "PROCESS", "OTHER"),
        ("d-0003", "CONDITION", "OTHER"),
    ]
    with pytest.raises(SystemExit):
        bd.audit_from_review({r["id"]: r for r in rows}, human, {"d-0001"})
    with pytest.raises(SystemExit):
        bd.parse_train_review(text.replace("Etiqueta: \n", "Etiqueta: MAYBE\n", 1))


def _round_c_inputs(n: int = 600):
    import numpy as np

    classes = bd.CLASSES
    rng = np.random.default_rng(0)
    rows = [
        {
            "id": f"d-{i:04d}",
            "text": f"Oración {i}.",
            "label": classes[i % 5],
            "domain": "standards" if i % 7 == 0 else "x",
            "page": "1",
        }
        for i in range(n)
    ]
    probs = rng.dirichlet(np.ones(5) * 0.4, size=n)
    return rows, probs


def test_round_c_covers_the_groups_without_repeating_what_was_reviewed() -> None:
    rows, probs = _round_c_inputs()
    previous = {f"d-{i:04d}" for i in range(100, 160)}  # reviewed in round B
    audited = {f"d-{i:04d}" for i in range(0, 20)}
    picked, groups = bd.pick_round(rows, probs, audited | previous, previous, bd.random.Random(1), bd.ROUNDS["c"])
    ids = [r["id"] for r in picked]
    assert len(ids) == len(set(ids)) == len(groups)
    assert not (set(ids) & audited)
    repeats = {i for i, g in groups.items() if g == "repeat"}
    assert len(repeats) == 30 and repeats <= previous  # only the repeats come from round B
    assert not ((set(ids) - repeats) & previous)
    counts = Counter(groups.values())
    assert counts["control"] == 60 and counts["condition"] <= 80 and counts["exception"] <= 40
    again = bd.pick_round(rows, probs, audited | previous, previous, bd.random.Random(1), bd.ROUNDS["c"])
    assert (picked, groups) == again  # same seed, same file


def test_round_c_apply_ignores_repeats_for_the_audit_and_measures_the_owner_against_himself() -> None:
    rows = _train_rows(6)
    by_id = {r["id"]: r for r in rows}
    previous = {"d-0001": ("RULE", ""), "d-0002": ("PROCESS", "")}
    human = {"d-0001": ("OTHER", ""), "d-0002": ("PROCESS", ""), "d-0003": ("RULE", "dudo"), "d-0004": ("OTHER", "")}
    records, repeats = bd.audit_from_round(by_id, human, previous, set())
    assert repeats == [("RULE", "OTHER"), ("PROCESS", "PROCESS")]  # round B label, round C label
    assert [(r["id"], r["old"], r["new"]) for r in records] == [
        ("d-0003", "CONDITION", "RULE"),
        ("d-0004", "RULE", "OTHER"),
    ]  # the repeats d-0001 and d-0002 are not here
    with pytest.raises(SystemExit):
        bd.audit_from_round(by_id, human, previous, {"d-0003"})


def test_a_partial_round_c_file_is_read_and_the_empty_entries_are_skipped() -> None:
    text = bd.render_train_review(_train_rows(3))
    filled = text.replace("Etiqueta: \nNota: \n", "Etiqueta: rule\nNota: \n", 1)
    assert list(bd.parse_train_review(filled, allow_empty=True)) == ["d-0000"]
    with pytest.raises(SystemExit):
        bd.parse_train_review(filled)


def test_wilson_interval_and_macro_f1_over_the_classes_the_owner_used() -> None:
    low, high = bd.wilson(10, 60)
    assert 0.09 < low < 0.167 < high < 0.29
    assert bd.wilson(0, 0) == (0.0, 0.0)
    assert bd.macro_f1(["RULE", "OTHER"], ["RULE", "RULE"]) == pytest.approx((2 / 3 + 0) / 2)


def test_round_d_puts_the_best_of_every_group_first_so_any_prefix_is_a_fair_sample() -> None:
    rows, probs = _round_c_inputs(1500)
    for i in range(0, 1500, 11):
        rows[i]["text"] = "ü " + rows[i]["text"]  # a nominal list item
    previous = {f"d-{i:04d}" for i in range(100, 160)}
    rnd = bd.ROUNDS["d"]
    picked, groups = bd.pick_round(rows, probs, previous, previous, bd.random.Random(1), rnd)
    assert len(picked) == len(groups) and not (
        {i for i, g in groups.items() if g != "repeat"} & previous
    )  # repeats are the only ones from before
    first = Counter(groups[r["id"]] for r in picked[:150])
    assert set(first) >= {"control", "standards", "list_items", "rule_to_condition_other", "network_disagrees"}
    assert first["control"] >= 15  # control is ~1/6 of the file, so ~1/6 of any prefix
    assert bd.LIST_ITEM.match("ü La promoción de un entorno favorable;") and bd.LIST_ITEM.match("¾ Las fechas")
    assert bd.LIST_ITEM.match("o Acciones para involucrar a los trabajadores;")  # "o" is a bullet in some PDFs
    assert not bd.LIST_ITEM.match("Oración 3.")
