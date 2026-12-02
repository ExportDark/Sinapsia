"""Labeling pilot (ROADMAP day 2, step A): 100 train sentences, Gemini vs. a second annotator.

Usage (from backend/):
    python scripts/pilot_label.py sample    # writes data/pilot/pilot_sample.jsonl
    python scripts/pilot_label.py gemini    # labels the sample with Gemini -> gemini_labels.json
    python scripts/pilot_label.py compare   # reads claude_labels.json -> comparison.{json,md}

claude_labels.json is {pilot_id: {"label": "RULE", "reason": "..."}}, written by the second
annotator without seeing gemini_labels.json.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
import warnings
from collections import Counter, defaultdict
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
warnings.filterwarnings("ignore")

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import create_db_engine  # noqa: E402
from app.models import Document, Sentence  # noqa: E402
from app.schemas.labeling import Label  # noqa: E402
from app.services.ai.llm.gemini import GeminiProvider  # noqa: E402
from app.services.ai.llm.labeling import MAX_BATCH, label_batch  # noqa: E402
from app.services.ingestion.sampling import cap_list_units  # noqa: E402

PILOT_SIZE = 100
CLASSES = [label.value for label in Label]
DISAGREEMENTS_SHOWN = 15


def pilot_dir() -> Path:
    path = get_settings().data_dir / "pilot"
    path.mkdir(parents=True, exist_ok=True)
    return path


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ sample


def cmd_sample() -> None:
    settings = get_settings()
    rng = random.Random(settings.seed)
    with Session(create_db_engine()) as session:
        docs = {d.id: d for d in session.scalars(select(Document))}
        train_ids = [i for i, d in docs.items() if d.stats.get("split") == "train"]
        pool = session.scalars(
            select(Sentence)
            .where(Sentence.document_id.in_(train_ids), ~Sentence.is_noise)
            .order_by(Sentence.document_id, Sentence.ordinal)
        ).all()
        eligible = cap_list_units(pool, rng)  # at most 3 list units per introduction
        by_domain: dict[str, list[Sentence]] = defaultdict(list)
        for s in eligible:
            by_domain[docs[s.document_id].stats["domain"]].append(s)

        per_domain = PILOT_SIZE // len(by_domain)
        picked: list[Sentence] = []
        for domain in sorted(by_domain):
            picked += rng.sample(by_domain[domain], min(per_domain, len(by_domain[domain])))
        rng.shuffle(picked)
        records = [
            {
                "pilot_id": f"p{n:03d}",
                "sentence_id": s.id,
                "domain": docs[s.document_id].stats["domain"],
                "document": docs[s.document_id].stats["source_id"],
                "page": s.page,
                "section_ref": s.section_ref,
                "is_list_unit": s.is_list_unit,
                "text": s.text,
            }
            for n, s in enumerate(picked, start=1)
        ]
    out = pilot_dir() / "pilot_sample.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    print(f"{len(records)} oraciones -> {out}")
    print(
        "por dominio:",
        dict(Counter(r["domain"] for r in records)),
        "| unidades de lista:",
        sum(r["is_list_unit"] for r in records),
    )
    print("elegibles por dominio (tras cap_list_units):", {d: len(v) for d, v in sorted(by_domain.items())})


def load_sample() -> list[dict]:
    path = pilot_dir() / "pilot_sample.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# ------------------------------------------------------------------ gemini


def cmd_gemini() -> None:
    sample = load_sample()
    provider = GeminiProvider.from_settings(get_settings())
    labels: dict[str, str] = {}
    started = time.time()
    batches = 0
    for start in range(0, len(sample), MAX_BATCH):
        chunk = sample[start : start + MAX_BATCH]
        for item in label_batch(provider, [(r["pilot_id"], r["text"]) for r in chunk]):
            labels[item.id] = item.label.value
        batches += 1
    write_json(pilot_dir() / "gemini_labels.json", labels)
    run = {
        "model": provider.model,
        "sentences": len(sample),
        "batches": batches,
        "seconds": round(time.time() - started, 1),
        "stats": provider.stats.as_dict(),
    }
    write_json(pilot_dir() / "gemini_run.json", run)
    print(json.dumps(run, indent=2))


# ------------------------------------------------------------------ compare


def cohen_kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def pick_disagreements(rows: list[dict], n: int, rng: random.Random) -> list[dict]:
    """Round-robin over (gemini, claude) pairs, most frequent first, so systematic confusions show up."""
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in rows:
        groups[(r["gemini"], r["claude"])].append(r)
    queues = [rng.sample(g, len(g)) for g in sorted(groups.values(), key=len, reverse=True)]
    picked: list[dict] = []
    while queues and len(picked) < n:
        for q in list(queues):
            if q and len(picked) < n:
                picked.append(q.pop())
            if not q:
                queues.remove(q)
    return picked


def cmd_compare() -> None:
    sample = {r["pilot_id"]: r for r in load_sample()}
    gemini = read_json(pilot_dir() / "gemini_labels.json")
    claude = {k: v["label"] for k, v in read_json(pilot_dir() / "claude_labels.json").items()}
    reasons = {k: v.get("reason", "") for k, v in read_json(pilot_dir() / "claude_labels.json").items()}
    ids = sorted(sample)
    assert set(gemini) == set(claude) == set(ids), "both annotators must label the same 100 sentences"
    g, c = [gemini[i] for i in ids], [claude[i] for i in ids]

    agree = sum(x == y for x, y in zip(g, c))
    matrix = {gl: {cl: sum(1 for x, y in zip(g, c) if x == gl and y == cl) for cl in CLASSES} for gl in CLASSES}
    rows = [
        {
            "pilot_id": i,
            "domain": sample[i]["domain"],
            "document": sample[i]["document"],
            "text": sample[i]["text"],
            "gemini": gemini[i],
            "claude": claude[i],
            "reason": reasons[i],
        }
        for i in ids
        if gemini[i] != claude[i]
    ]
    result = {
        "n": len(ids),
        "agreement": agree / len(ids),
        "cohen_kappa": cohen_kappa(g, c),
        "distribution": {"gemini": {k: Counter(g)[k] for k in CLASSES}, "claude": {k: Counter(c)[k] for k in CLASSES}},
        "confusion_rows_gemini_cols_claude": matrix,
        "agreement_by_domain": {
            d: round(
                sum(gemini[i] == claude[i] for i in ids if sample[i]["domain"] == d)
                / sum(1 for i in ids if sample[i]["domain"] == d),
                3,
            )
            for d in sorted({sample[i]["domain"] for i in ids})
        },
        "disagreements": rows,
    }
    write_json(pilot_dir() / "comparison.json", result)

    shown = pick_disagreements(rows, DISAGREEMENTS_SHOWN, random.Random(get_settings().seed))
    md = [
        "# Piloto de etiquetado: Gemini vs. Claude",
        "",
        f"- Acuerdo: **{agree}/{len(ids)} = {100 * agree / len(ids):.0f} %**; kappa de Cohen: **{result['cohen_kappa']:.3f}**",
        f"- Acuerdo por dominio: {result['agreement_by_domain']}",
        "",
        "## Distribución por clase",
        "",
        "| clase | Gemini | Claude |",
        "|---|---:|---:|",
    ]
    md += [f"| {k} | {result['distribution']['gemini'][k]} | {result['distribution']['claude'][k]} |" for k in CLASSES]
    md += [
        "",
        "## Matriz de confusión (filas = Gemini, columnas = Claude)",
        "",
        "| Gemini \\ Claude | " + " | ".join(CLASSES) + " |",
        "|---|" + "---:|" * len(CLASSES),
    ]
    md += [f"| **{gl}** | " + " | ".join(str(matrix[gl][cl]) for cl in CLASSES) + " |" for gl in CLASSES]
    md += ["", f"## {len(shown)} desacuerdos (de {len(rows)})", ""]
    for r in shown:
        md += [
            f"- `{r['pilot_id']}` ({r['domain']}) Gemini **{r['gemini']}** / Claude **{r['claude']}**: {r['text']}",
            f"  - Razón de Claude: {r['reason']}",
        ]
    (pilot_dir() / "comparison.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["sample", "gemini", "compare"])
    {"sample": cmd_sample, "gemini": cmd_gemini, "compare": cmd_compare}[parser.parse_args().command]()
