"""Final report: metrics against the human labels, partial reviews and the outputs (no models, no e5)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import final_report as fr  # noqa: E402

ROWS = [
    {"id": "a", "split": "test_in", "label": "RULE"},
    {"id": "b", "split": "test_in", "label": "OTHER"},
    {"id": "c", "split": "test_in", "label": "PROCESS"},
    {"id": "d", "split": "test_out", "label": "CONDITION"},
    {"id": "e", "split": "test_out", "label": "OTHER"},
]


def _predictions() -> dict:
    return {
        "network": {"a": "RULE", "b": "OTHER", "c": "OTHER", "d": "CONDITION", "e": "OTHER"},
        "baseline": {"a": "RULE", "b": "RULE", "c": "PROCESS", "d": "OTHER", "e": "OTHER"},
        "claude": {r["id"]: r["label"] for r in ROWS},
    }


def test_human_labels_are_the_reference_and_unreviewed_rows_are_left_out() -> None:
    human = {"a": "RULE", "b": "OTHER", "c": "PROCESS", "d": "CONDITION"}  # "e" not reviewed yet
    result = fr.evaluate(ROWS, human, _predictions())
    assert (result["test_in"]["n"], result["test_in"]["reviewed"]) == (3, 3)
    assert (result["test_out"]["n"], result["test_out"]["reviewed"]) == (2, 1)
    assert result["test_in"]["systems"]["network"]["accuracy"] == 2 / 3
    assert result["test_in"]["systems"]["claude"]["accuracy"] == 1.0
    assert result["test_in"]["kappa_claude_human"] == 1.0
    assert result["test_out"]["systems"]["baseline"]["accuracy"] == 0.0
    assert result["test_out"]["kappa_claude_human"] is None  # one sentence: kappa is undefined, never NaN


def test_a_split_without_reviews_has_no_systems() -> None:
    result = fr.evaluate(ROWS, {"a": "RULE"}, _predictions())
    assert result["test_out"] == {"n": 2, "reviewed": 0, "systems": {}}
    md = "\n".join(
        fr.markdown(result, {"network": 0.01, "baseline": 0.005}, partial=True, classifier_file="classifier_v2.pt")
    )
    assert "**Parcial:**" in md and "Fuera de dominio" not in md.split("## Resumen")[1].split("## Metas")[0]


def test_outputs_are_written(tmp_path) -> None:
    human = {r["id"]: r["label"] for r in ROWS}
    result = fr.evaluate(ROWS, human, _predictions())
    fr.plot_confusion(result, "test_in", tmp_path / "c.png")
    fr.plot_f1(result, tmp_path / "f.png")
    assert (tmp_path / "c.png").stat().st_size > 0 and (tmp_path / "f.png").stat().st_size > 0
    md = "\n".join(
        fr.markdown(result, {"network": 0.01, "baseline": 0.005}, partial=False, classifier_file="classifier_v2.pt")
    )
    assert "Parcial" not in md and "| En dominio | 3/3 | Red neuronal |" in md
    assert "Fuera de dominio no más de ~10 puntos abajo" in md


def test_human_labels_load_from_the_review_csv(tmp_path) -> None:
    path = tmp_path / "review.csv"
    path.write_text(
        "﻿id,split,domain,page,text,human_label,notes\n"
        "a,test_in,academic,1,Texto,RULE,\nb,test_in,academic,1,Otro,,duda\n",
        encoding="utf-8",
    )
    assert fr.load_human_labels(path) == {"a": "RULE"}
