"""Rewrites the `fold` field of datasets/train.jsonl with leakage-free folds (run after build_embeddings.py).

Usage (from backend/):  python scripts/make_folds.py
Real sentences (`claude`, `claude_mined`) get a fold 0-4 and a `group` id (sentences that must never be
separated, also used for the inner early-stopping split); synthetic ones keep both `null`.
Writes reports/folds_report.md with the leakage before and after.
"""

from __future__ import annotations

import json
import sys
import warnings
from collections import Counter
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
warnings.filterwarnings("ignore")

import numpy as np  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import create_db_engine  # noqa: E402
from app.models import Document, Sentence  # noqa: E402
from app.services.ai.neural_network.folds import (  # noqa: E402
    N_FOLDS,
    assign_folds,
    group_ids,
    near_duplicate_leakage,
)

CLASSES = ["RULE", "CONDITION", "PROCESS", "EXCEPTION", "OTHER"]


def main() -> int:
    settings = get_settings()
    path = settings.datasets_dir / "train.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    index = json.loads((BACKEND_DIR / "storage" / "embeddings" / "sentences_index.json").read_text(encoding="utf-8"))
    matrix = np.load(BACKEND_DIR / "storage" / "embeddings" / "sentences.npy")
    position = {item["id"]: i for i, item in enumerate(index)}
    real = [r for r in rows if r["label_source"] != "synthetic"]
    vectors = matrix[[position[r["id"]] for r in real]]
    ordinals = [int(r["id"].rpartition("-")[2]) for r in real]
    with Session(create_db_engine()) as session:
        source = {d.id: d.stats["source_id"] for d in session.scalars(select(Document)) if "source_id" in d.stats}
        intro = {
            (source[s.document_id], s.ordinal): s.list_intro
            for s in session.scalars(select(Sentence).where(Sentence.list_intro.is_not(None)))
            if s.document_id in source
        }
    list_intros = [intro.get((r["doc_id"], o)) for r, o in zip(real, ordinals, strict=True)]
    groups = group_ids([r["doc_id"] for r in real], ordinals, list_intros, vectors)
    labels = [r["label"] for r in real]
    old = np.array([r["fold"] for r in real])
    new = assign_folds(labels, groups, settings.seed)
    leak_old, leak_new = near_duplicate_leakage(vectors, old), near_duplicate_leakage(vectors, new)
    for r, f, g in zip(real, new, groups, strict=True):
        r["fold"], r["group"] = int(f), int(g)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")

    sizes = Counter(groups.tolist())
    md = ["# Folds sin fuga (día 3)", ""]
    md += [
        f"- Oraciones reales: {len(real)}; grupos: {len(sizes)}; el grupo más grande tiene {max(sizes.values())} oraciones.",
        "- Un grupo junta: ventanas de 25 oraciones consecutivas del mismo documento, ítems de la misma introducción de lista "
        "y casi duplicados (coseno e5 ≥ 0.95). `StratifiedGroupKFold` reparte los grupos conservando el balance de clases.",
        "",
        "## Fuga de casi duplicados (coseno ≥ 0.95)",
        "",
        "| folds | pares casi duplicados | pares en folds distintos | filas con vecino casi duplicado en otro fold |",
        "|---|---|---|---|",
        f"| anteriores (estratificados por clase) | {leak_old['pairs']} | {leak_old['pairs_across_folds']} | {100 * leak_old['rows_with_neighbour_in_other_fold']:.1f} % |",
        f"| nuevos (por grupos) | {leak_new['pairs']} | {leak_new['pairs_across_folds']} | {100 * leak_new['rows_with_neighbour_in_other_fold']:.1f} % |",
        "",
        "## Reales por pliegue y clase",
        "",
        "| pliegue | " + " | ".join(CLASSES) + " | total |",
        "|---|" + "---|" * (len(CLASSES) + 1),
    ]
    for f in range(N_FOLDS):
        counts = Counter(r["label"] for r, ff in zip(real, new, strict=True) if ff == f)
        md.append(f"| {f} | " + " | ".join(str(counts[c]) for c in CLASSES) + f" | {sum(counts.values())} |")
    domains = sorted({r["domain"] for r in real})
    md += [
        "",
        "## Dominios por pliegue",
        "",
        "| pliegue | " + " | ".join(domains) + " |",
        "|---|" + "---|" * len(domains),
    ]
    for f in range(N_FOLDS):
        counts = Counter(r["domain"] for r, ff in zip(real, new, strict=True) if ff == f)
        md.append(f"| {f} | " + " | ".join(str(counts[d]) for d in domains) + " |")
    out = settings.reports_dir / "folds_report.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
