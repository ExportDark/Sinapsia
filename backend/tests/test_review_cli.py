"""review_cli: answers are saved at once, undo and resume work, and no model label is ever shown."""

import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import review_cli as rc  # noqa: E402

ROWS = [{"id": f"doc-{i:04d}", "split": "test_in", "domain": "academic", "page": "1", "text": f"Oración {i}.",
         "human_label": "", "notes": ""} for i in range(3)]  # fmt: skip


@pytest.fixture
def review(tmp_path, monkeypatch, capsys):
    csv_path, hist_path = tmp_path / "test_review.csv", tmp_path / "review_history.json"
    rc.save_rows(csv_path, ROWS)
    monkeypatch.setattr(rc, "review_paths", lambda: (csv_path, hist_path))
    monkeypatch.setattr(rc, "create_db_engine", lambda: create_engine("sqlite://"))
    monkeypatch.setattr(
        rc, "context_for", lambda session, row_id: {"previous": "Anterior.", "section_title": "Sección X"}
    )
    return csv_path, hist_path


def play(keys: list[str], notes: list[str] | None = None) -> int:
    it, nt = iter(keys), iter(notes or [])
    return rc.run([], key_source=lambda: next(it), note_source=lambda _prompt: next(nt))


def test_answers_are_saved_after_each_key_and_resume(review):
    csv_path, _ = review
    assert play(["1", "4", "q"]) == 0
    rows = rc.load_rows(csv_path)
    assert [r["human_label"] for r in rows] == ["RULE", "EXCEPTION", ""]
    assert play(["5"]) == 0  # resumes at the third sentence and finishes
    assert [r["human_label"] for r in rc.load_rows(csv_path)] == ["RULE", "EXCEPTION", "OTHER"]


def test_undo_and_note(review):
    csv_path, _ = review
    play(["n", "2", "3", "u", "q"], notes=["dudosa"])
    rows = rc.load_rows(csv_path)
    assert rows[0]["human_label"] == "CONDITION" and rows[0]["notes"] == "dudosa"
    assert rows[1]["human_label"] == ""  # the PROCESS answer was undone


def test_undo_survives_a_restart(review):
    csv_path, _ = review
    play(["1", "2", "q"])
    play(["u", "q"])  # a new session undoes the last answer of the previous one
    assert [r["human_label"] for r in rc.load_rows(csv_path)] == ["RULE", "", ""]


def test_screen_shows_context_but_no_model_label(review, capsys):
    play(["q"])
    out = capsys.readouterr().out
    assert "Sección X" in out and "Anterior." in out and "Oración 0." in out
    assert "gemini" not in out.lower() and "claude" not in out.lower()
