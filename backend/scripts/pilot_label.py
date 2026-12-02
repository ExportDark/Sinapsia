"""Labeling pilot and guide validation (ROADMAP day 2): Gemini vs. a second annotator.

Usage (from backend/):
    python scripts/pilot_label.py [--stage S] sample    # writes data/<S>/<S>_sample.jsonl
    python scripts/pilot_label.py [--stage S] gemini [--model M]   # labels the sample -> gemini_labels.json
    python scripts/pilot_label.py [--stage S] compare   # reads claude_labels.json -> comparison.{json,md}

Stages: `pilot` (100 train sentences, ids p001..) and `validation` (50 new train sentences, ids v001..,
never in the pilot, deduplicated against the test documents).
claude_labels.json is {sample_id: {"label": "RULE", "reason": "..."}}, written by the second
annotator without seeing gemini_labels.json.
"""

from __future__ import annotations

import argparse
import json
import random
import re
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
from app.services.ingestion.dedup import dedup, normalize_text  # noqa: E402
from app.services.ingestion.sampling import cap_list_units  # noqa: E402

STAGES = {  # name -> (id prefix, sample size)
    "pilot": ("p", 100),
    "validation": ("v", 50),
    "validation2": ("w", 50),
    "exceptions": ("x", 20),  # train sentences with an exception marker, to validate EXCEPTION
}
PRIOR_STAGES = {  # sentences of these stages are never sampled again
    "validation": ["pilot"],
    "validation2": ["pilot", "validation"],
    "exceptions": ["pilot", "validation", "validation2"],
}
EXCEPTION_MARKERS = re.compile(
    r"\b(salvo|excepto|a menos que|con excepci[oó]n de|no estar[aá] obligad[oa]|no ser[aá] aplicable|no aplica)\b",
    re.IGNORECASE,
)
STAGE = "pilot"
CLASSES = [label.value for label in Label]
DISAGREEMENTS_SHOWN = 15


def pilot_dir() -> Path:
    path = get_settings().data_dir / STAGE
    path.mkdir(parents=True, exist_ok=True)
    return path


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ sample


def cmd_sample() -> None:
    prefix, size = STAGES[STAGE]
    settings = get_settings()
    rng = random.Random(settings.seed)
    with Session(create_db_engine()) as session:
        docs = {d.id: d for d in session.scalars(select(Document))}
        source = lambda s: docs[s.document_id].stats["source_id"]  # noqa: E731
        everything = session.scalars(select(Sentence).where(~Sentence.is_noise)).all()
        everything.sort(key=lambda s: (source(s), s.ordinal))
        unique, _ = dedup(  # before any sampling (DECISIONS §4); test copies win over train
            everything,
            key=lambda s: s.text,
            split_of=lambda s: docs[s.document_id].stats["split"],
            document_of=source,
        )
        pool = [s for s in unique if docs[s.document_id].stats["split"] == "train"]
        used = {r["sentence_id"] for stage in PRIOR_STAGES.get(STAGE, []) for r in load_sample(stage)}
        used_texts = {normalize_text(s.text) for s in pool if s.id in used}
        pool = [s for s in pool if s.id not in used and normalize_text(s.text) not in used_texts]
        if STAGE == "exceptions":
            pool = [s for s in pool if EXCEPTION_MARKERS.search(s.text)]
        eligible = cap_list_units(pool, rng)  # at most 3 list units per introduction
        by_domain: dict[str, list[Sentence]] = defaultdict(list)
        for s in eligible:
            by_domain[docs[s.document_id].stats["domain"]].append(s)

        base, extra = divmod(size, len(by_domain))
        picked: list[Sentence] = []
        for n, domain in enumerate(sorted(by_domain)):
            want = base + (1 if n < extra else 0)
            picked += rng.sample(by_domain[domain], min(want, len(by_domain[domain])))
        if len(picked) < size:  # a domain ran short (e.g. few exception sentences): top up from the rest
            chosen = {s.id for s in picked}
            rest = [s for s in eligible if s.id not in chosen]
            picked += rng.sample(rest, min(size - len(picked), len(rest)))
        rng.shuffle(picked)
        records = [
            {
                "pilot_id": f"{prefix}{n:03d}",
                "sentence_id": s.id,
                "domain": docs[s.document_id].stats["domain"],
                "document": source(s),
                "page": s.page,
                "section_ref": s.section_ref,
                "is_list_unit": s.is_list_unit,
                "text": s.text,
            }
            for n, s in enumerate(picked, start=1)
        ]
    out = pilot_dir() / f"{STAGE}_sample.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    print(f"{len(records)} oraciones -> {out}")
    print(
        "por dominio:",
        dict(Counter(r["domain"] for r in records)),
        "| unidades de lista:",
        sum(r["is_list_unit"] for r in records),
    )
    print("elegibles por dominio (tras cap_list_units):", {d: len(v) for d, v in sorted(by_domain.items())})


def load_sample(stage: str | None = None) -> list[dict]:
    path = get_settings().data_dir / (stage or STAGE) / f"{stage or STAGE}_sample.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# ------------------------------------------------------------------ gemini


def cmd_gemini(model: str | None = None) -> None:
    sample = load_sample()
    settings = get_settings()
    provider = GeminiProvider.from_settings(settings, model or settings.gemini_model_label)
    labels: dict[str, str] = {}
    garbled: list[str] = []
    started = time.time()
    batches = 0
    for start in range(0, len(sample), MAX_BATCH):
        chunk = sample[start : start + MAX_BATCH]
        for item in label_batch(provider, [(r["pilot_id"], r["text"]) for r in chunk]):
            labels[item.id] = item.label.value
            if item.garbled:
                garbled.append(item.id)
        batches += 1
    suffix = f"_{model}" if model else ""
    write_json(pilot_dir() / f"gemini_labels{suffix}.json", labels)
    write_json(pilot_dir() / f"gemini_garbled{suffix}.json", sorted(garbled))
    run = {
        "model": provider.model,
        "sentences": len(sample),
        "batches": batches,
        "seconds": round(time.time() - started, 1),
        "stats": provider.stats.as_dict(),
    }
    write_json(pilot_dir() / f"gemini_run{suffix}.json", run)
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
    claude_garbled = {k for k, v in read_json(pilot_dir() / "claude_labels.json").items() if v.get("garbled")}
    gemini_garbled = (
        set(read_json(pilot_dir() / "gemini_garbled.json")) if (pilot_dir() / "gemini_garbled.json").exists() else set()
    )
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
        f"# Etiquetado ({STAGE}): Gemini vs. Claude",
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
    both = claude_garbled & gemini_garbled
    md += [
        "",
        f"- Basura (`garbled`): Gemini {len(gemini_garbled)}, Claude {len(claude_garbled)}, ambos {len(both)}",
        f"  - solo Gemini: {sorted(gemini_garbled - claude_garbled)} · solo Claude: {sorted(claude_garbled - gemini_garbled)}",
    ]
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
    parser.add_argument("--stage", choices=list(STAGES), default="pilot")
    parser.add_argument("--model", help="Gemini model for the `gemini` command (default: GEMINI_MODEL_LABEL)")
    parser.add_argument("command", choices=["sample", "gemini", "compare"])
    args = parser.parse_args()
    STAGE = args.stage
    if args.command == "gemini":
        cmd_gemini(args.model)
    else:
        {"sample": cmd_sample, "compare": cmd_compare}[args.command]()
