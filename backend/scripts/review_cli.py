"""Blind terminal review of the test sentences (data/review/test_review.csv, DECISIONS §4).

Usage (from backend/, PowerShell):
    .\\.venv\\Scripts\\python.exe scripts\\review_cli.py
    .\\.venv\\Scripts\\python.exe scripts\\review_cli.py --status     # progress only

Keys: 1 RULE, 2 CONDITION, 3 PROCESS, 4 EXCEPTION, 5 OTHER; n = add a note; u = undo the last answer;
q = quit. Every answer is written to the CSV at once, so you can quit and resume anywhere. Model labels
are never read or shown (only the CSV and the neighbouring sentences from SQLite are used).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import create_db_engine  # noqa: E402
from app.models import Document, Sentence  # noqa: E402

KEYS = {"1": "RULE", "2": "CONDITION", "3": "PROCESS", "4": "EXCEPTION", "5": "OTHER"}
FIELDS = ["id", "split", "domain", "page", "text", "human_label", "notes"]


def review_paths() -> tuple[Path, Path]:
    folder = get_settings().data_dir / "review"
    return folder / "test_review.csv", folder / "review_history.json"


def load_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save_rows(path: Path, rows: list[dict]) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows({k: row.get(k, "") for k in FIELDS} for row in rows)
    os.replace(tmp, path)


def load_history(path: Path, rows: list[dict]) -> list[str]:
    """Ids in the order they were answered (for undo); ids that are no longer answered are dropped."""
    answered = {r["id"] for r in rows if r["human_label"]}
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    order = [i for i in saved if i in answered]
    return order + [r["id"] for r in rows if r["id"] in answered and r["id"] not in order]


def save_history(path: Path, history: list[str]) -> None:
    path.write_text(json.dumps(history), encoding="utf-8", newline="\n")


def context_for(session: Session, row_id: str) -> dict:
    """Neighbouring sentences and section data of a review row, from SQLite. Never a model label."""
    doc_id, _, ordinal = row_id.rpartition("-")
    docs = [d for d in session.scalars(select(Document)) if d.stats.get("source_id") == doc_id]
    if not docs:
        return {}
    wanted = {int(ordinal) - 1, int(ordinal), int(ordinal) + 1}
    found = {
        s.ordinal: s
        for s in session.scalars(
            select(Sentence).where(Sentence.document_id == docs[0].id, Sentence.ordinal.in_(wanted))
        )
    }
    current = found.get(int(ordinal))
    return {
        "previous": found[int(ordinal) - 1].text if int(ordinal) - 1 in found else None,
        "next": found[int(ordinal) + 1].text if int(ordinal) + 1 in found else None,
        "section_title": current.section_title if current else None,
        "list_intro": current.list_intro if current else None,
    }


def read_key() -> str:
    if os.name == "nt":
        import msvcrt

        return msvcrt.getwch().lower()
    return (input("> ").strip() or " ")[:1].lower()


def show(row: dict, ctx: dict, n: int, total: int, done: int) -> None:
    print("\033[2J\033[H" if sys.stdout.isatty() else "\n" + "-" * 70)
    print(f"[{n}/{total}]  respondidas: {done}   {row['split']} · {row['domain']} · pág. {row['page']}")
    if ctx.get("section_title"):
        print(f"Sección: {ctx['section_title']}")
    if ctx.get("list_intro"):
        print(f"Introducción de lista: {ctx['list_intro']}")
    if ctx.get("previous"):
        print(f"\n  (anterior) {' '.join(ctx['previous'].split())}")
    print(f"\n>>> {' '.join(row['text'].split())}\n")
    if ctx.get("next"):
        print(f"  (siguiente) {' '.join(ctx['next'].split())}")
    if row.get("notes"):
        print(f"\nNota: {row['notes']}")
    print("\n1 RULE · 2 CONDITION · 3 PROCESS · 4 EXCEPTION · 5 OTHER   |   n nota · u deshacer · q salir")


def run(argv: list[str] | None = None, key_source=read_key, note_source=input) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--status", action="store_true")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    csv_path, history_path = review_paths()
    rows = load_rows(csv_path)
    history = load_history(history_path, rows)
    by_id = {r["id"]: r for r in rows}
    total = len(rows)

    def counts() -> str:
        done = sum(1 for r in rows if r["human_label"])
        return f"{done}/{total} etiquetadas, {total - done} pendientes"

    if args.status:
        print(counts())
        return 0
    with Session(create_db_engine()) as session:
        while True:
            pending = [r for r in rows if not r["human_label"]]
            if not pending:
                print(f"\nListo: {counts()}. Avísame y fusiono tus etiquetas al dataset.")
                return 0
            row = pending[0]
            n = total - len(pending) + 1
            show(row, context_for(session, row["id"]), n, total, total - len(pending))
            key = key_source()
            if key in KEYS:
                row["human_label"] = KEYS[key]
                history.append(row["id"])
                save_rows(csv_path, rows)
                save_history(history_path, history)
            elif key == "n":
                row["notes"] = note_source("Nota: ").strip()
                save_rows(csv_path, rows)
            elif key == "u":
                if history:
                    by_id[history.pop()]["human_label"] = ""
                    save_rows(csv_path, rows)
                    save_history(history_path, history)
            elif key == "q":
                print(f"\nGuardado. {counts()}. Vuelve a correr el mismo comando para seguir.")
                return 0


if __name__ == "__main__":
    sys.exit(run())
