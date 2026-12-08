"""Ingest every PDF under data/raw/<split>/<domain>/<id>.pdf into SQLite and print a quality report.

Usage (from backend/):  python scripts/ingest_corpus.py [--db URL] [--report PATH]

With `--classify` the trained classifier (trained_models/classifier_v2.pt) also labels every sentence and applies the
chunk filter (`chunks.sent_to_llm`, DECISIONS §3); the report then lists how many chunks each document skips.
Re-running replaces each document (deterministic ids), so it is idempotent. The tables are created
with `create_all` (no migrations): after a schema change, delete storage/sqlite/sinapsia.db first.
A source in data/sources.yaml may declare `section: {start, end}` to keep only part of the PDF.
"""

from __future__ import annotations

import argparse
import random
import sys
import uuid
import warnings
from collections import Counter, defaultdict
from pathlib import Path

import yaml

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
warnings.filterwarnings("ignore")

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import create_db_engine, init_db  # noqa: E402
from app.models import Document, Sentence  # noqa: E402
from app.services.ingestion.sampling import MAX_LIST_UNITS_PER_INTRO, cap_list_units  # noqa: E402
from app.services.ingestion.segmentation import SectionSlice  # noqa: E402
from app.services.ingestion.service import classify_document, ingest_pdf, save_ingested  # noqa: E402

SOURCES_FILE = BACKEND_DIR / "data" / "sources.yaml"
NAMESPACE = uuid.NAMESPACE_URL
NOISE_SAMPLE = 15
ARTICLE_SAMPLE = 5
TITLE_SAMPLE = 3
INTRO_SAMPLE = 3


def document_id(source_id: str) -> str:
    return str(uuid.uuid5(NAMESPACE, f"sinapsia:{source_id}"))


def load_sections() -> dict[str, SectionSlice]:
    sources = yaml.safe_load(SOURCES_FILE.read_text(encoding="utf-8"))["sources"]
    return {s["id"]: SectionSlice(**s["section"]) for s in sources if s.get("section")}


def clip(text: str, n: int = 300) -> str:
    return text if len(text) <= n else text[:n] + "…"


def pct(part: int, whole: int) -> str:
    return f"{100 * part / whole:.1f} %" if whole else "-"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=None, help="SQLAlchemy URL (default: settings.sqlite_path)")
    parser.add_argument("--report", default=None, help="Markdown report path (default: reports/ingest_report.md)")
    parser.add_argument(
        "--classify", action="store_true", help="run the classifier and the chunk filter on each document"
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    settings = get_settings()
    raw_dir = settings.raw_dir
    report_path = Path(args.report) if args.report else settings.reports_dir / "ingest_report.md"
    sections = load_sections()
    engine = create_db_engine(args.db)
    init_db(engine)

    pdfs = sorted(raw_dir.glob("*/*/*.pdf"))
    if not pdfs:
        print(f"No PDFs under {raw_dir}")
        return 1

    classifier = None
    if args.classify:
        from app.services.ai.neural_network.classifier import SentenceClassifier

        classifier = SentenceClassifier.load()
    failures: list[str] = []
    with Session(engine) as session:
        for pdf in pdfs:
            split, domain, source_id = pdf.parent.parent.name, pdf.parent.name, pdf.stem
            try:
                result = ingest_pdf(pdf, title=source_id, section=sections.get(source_id))
                save_ingested(
                    session,
                    result,
                    document_id=document_id(source_id),
                    extra_stats={"source_id": source_id, "domain": domain, "split": split},
                )
                if classifier is not None:
                    classify_document(session, document_id(source_id), classifier)
                session.commit()
            except Exception as exc:  # report and continue with the rest of the corpus
                session.rollback()
                failures.append(f"{source_id}: {type(exc).__name__}: {exc}")

        docs = session.scalars(select(Document).order_by(Document.stats["split"].as_string(), Document.title)).all()
        by_doc = {d.id: d.stats["source_id"] for d in docs}
        out: list[str] = ["# Informe de ingesta", ""]

        out += [
            "## Por documento",
            "",
            "| id | split | dominio | págs | oraciones | ruido | % ruido | listas unidas | fragmentos |",
            "|---|---|---|---:|---:|---:|---:|---:|---:|",
        ]
        for d in docs:
            s = d.stats
            out.append(
                f"| {s['source_id']} | {s['split']} | {s['domain']} | {d.page_count} | {s['sentences']} | "
                f"{s['noise']} | {pct(s['noise'], s['sentences'])} | {s['list_units']} | {s['chunks']} |"
            )

        if classifier is not None:
            out += [
                "",
                f"## Filtro por fragmento (umbral {classifier.threshold:.2f}; se omite un fragmento si todas sus oraciones son ruido u OTHER con p ≥ umbral)",
                "",
                "| id | split | fragmentos | omitidos | % omitidos |",
                "|---|---|---:|---:|---:|",
            ]
            total_chunks = total_skipped = 0
            for d in docs:
                f = d.stats["filter"]
                total_chunks, total_skipped = total_chunks + f["chunks"], total_skipped + f["chunks_skipped"]
                out.append(
                    f"| {d.stats['source_id']} | {d.stats['split']} | {f['chunks']} | {f['chunks_skipped']} | "
                    f"{pct(f['chunks_skipped'], f['chunks'])} |"
                )
            out.append(f"| **total** | | {total_chunks} | {total_skipped} | {pct(total_skipped, total_chunks)} |")

        groups: dict[tuple[str, str], list[Document]] = defaultdict(list)
        for d in docs:
            groups[(d.stats["split"], d.stats["domain"])].append(d)
        out += [
            "",
            "## Totales sin ruido por split y dominio",
            "",
            "| split | dominio | documentos | oraciones sin ruido | ruido |",
            "|---|---|---:|---:|---:|",
        ]
        for (split, domain), group in sorted(groups.items()):
            total = sum(d.stats["sentences"] for d in group)
            noise = sum(d.stats["noise"] for d in group)
            out.append(f"| {split} | {domain} | {len(group)} | {total - noise} | {noise} |")

        all_noise = session.scalars(select(Sentence).where(Sentence.is_noise)).all()
        reasons = Counter(r.noise_reason for r in all_noise)
        out += ["", "## Motivos de ruido", "", "| motivo | oraciones |", "|---|---:|"]
        out += [f"| {reason} | {n} |" for reason, n in reasons.most_common()]

        rng = random.Random(settings.seed)
        out += ["", f"## {NOISE_SAMPLE} ejemplos de ruido al azar (¿se tiró alguna regla real?)", ""]
        for r in sorted(
            rng.sample(all_noise, min(NOISE_SAMPLE, len(all_noise))), key=lambda r: (r.document_id, r.ordinal)
        ):
            out.append(f"- `{by_doc[r.document_id]}` p. {r.page} **[{r.noise_reason}]**: {clip(r.text)}")

        articles = session.scalars(select(Sentence).where(Sentence.section_ref.like("Art.%"))).all()
        out += ["", f"## {ARTICLE_SAMPLE} ejemplos con section_ref de artículo (de {len(articles)})", ""]
        for r in sorted(
            rng.sample(articles, min(ARTICLE_SAMPLE, len(articles))), key=lambda r: (r.document_id, r.ordinal)
        ):
            out.append(f"- `{by_doc[r.document_id]}` p. {r.page} **[{r.section_ref}]**: {clip(r.text)}")

        titled = session.scalars(select(Sentence).where(Sentence.section_title.is_not(None))).all()
        out += ["", f"## {TITLE_SAMPLE} ejemplos con section_title (de {len(titled)} oraciones con título)", ""]
        for r in sorted(rng.sample(titled, min(TITLE_SAMPLE, len(titled))), key=lambda r: (r.document_id, r.ordinal)):
            out.append(
                f"- `{by_doc[r.document_id]}` p. {r.page} **[{clip(r.section_title, 120)}]**: {clip(r.text, 160)}"
            )

        list_units = session.scalars(
            select(Sentence)
            .where(Sentence.is_list_unit, ~Sentence.is_noise)
            .order_by(Sentence.document_id, Sentence.ordinal)
        ).all()
        eligible = cap_list_units(list_units, random.Random(settings.seed))
        out += [
            "",
            f"## Unidades de lista elegibles para muestreo (máx. {MAX_LIST_UNITS_PER_INTRO} por introducción)",
            "",
            "| documento | unidades de lista | introducciones distintas | elegibles |",
            "|---|---:|---:|---:|",
        ]
        for d in docs:
            mine = [r for r in list_units if r.document_id == d.id]
            if mine:
                n_eligible = sum(r.document_id == d.id for r in eligible)
                out.append(
                    f"| {d.stats['source_id']} | {len(mine)} | {len({r.list_intro for r in mine})} | {n_eligible} |"
                )

        # A trimmed introduction starts mid-sentence (lowercase): it is the tail of a longer one.
        long_intros = [r for r in list_units if r.list_intro and r.list_intro[0].islower() and len(r.list_intro) >= 100]
        out += [
            "",
            f"## {INTRO_SAMPLE} ejemplos de unidades de lista con introducción recortada (de {len(long_intros)})",
            "",
        ]
        for r in sorted(
            rng.sample(long_intros, min(INTRO_SAMPLE, len(long_intros))), key=lambda r: (r.document_id, r.ordinal)
        ):
            out.append(
                f"- `{by_doc[r.document_id]}` p. {r.page} ({len(r.list_intro)} car. de introducción): {clip(r.text, 450)}"
            )

        if failures:
            out += ["", "## Fallos", ""] + [f"- {f}" for f in failures]

    report = "\n".join(out) + "\n"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(report, encoding="utf-8")
    print(report)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
