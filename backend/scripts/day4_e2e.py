"""Day 4 end-to-end run: one downloaded PDF through the whole pipeline, report in reports/day4/.

Usage (from backend/):  python scripts/day4_e2e.py [--source tecnm_cap12_residencia]

Needs GEMINI_API_KEY in backend/.env and the PDF in data/raw (python scripts/download_sources.py). Uses GEMINI_MODEL
(Lite) and the disk cache: running it again costs no quota. The document id is fixed per source, so a second run
re-processes the same document instead of adding a copy.
"""

from __future__ import annotations

import argparse
import sys
import uuid
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.core.database import get_session_factory  # noqa: E402
from app.models import Document, Evidence, Job, Node, Relation  # noqa: E402
from app.services.pipeline import Pipeline, Source, graph_counts, run_job  # noqa: E402

NAMESPACE = uuid.UUID("6f1d2c1e-3b0a-4c8e-9d7a-5a4b3c2d1e0f")  # stable document id per source


def find_pdf(raw_dir: Path, source_id: str) -> Path:
    matches = sorted(raw_dir.glob(f"*/*/{source_id}.pdf"))
    if not matches:
        raise SystemExit(f"No encuentro {source_id}.pdf en {raw_dir}: corre python scripts/download_sources.py")
    return matches[0]


def report(session, doc: Document, job: Job, source_id: str) -> str:
    stats, knowledge = doc.stats, doc.stats.get("knowledge", {})
    created = knowledge.get("relations_created_chunk", 0) + knowledge.get("relations_created_cross_chunk", 0)
    proposed = knowledge.get("relations", 0) + knowledge.get("second_pass_pairs_related", 0)
    dropped = stats.get("relations_dropped_bad_quote", 0)
    llm = knowledge.get("llm", {})
    doc_relations = list(
        session.scalars(
            select(Relation).join(Evidence, Evidence.relation_id == Relation.id).where(Evidence.document_id == doc.id)
        ).unique()
    )
    doc_node_ids = set(session.scalars(select(Evidence.node_id).where(Evidence.document_id == doc.id)))
    node_types: dict[str, int] = {}
    for node in session.scalars(select(Node).where(Node.id.in_(doc_node_ids))):
        node_types[node.type] = node_types.get(node.type, 0) + 1
    rel_types: dict[str, int] = {}
    for r in doc_relations:
        rel_types[r.type] = rel_types.get(r.type, 0) + 1

    lines = [
        f"# Día 4: prueba de punta a punta con `{source_id}`",
        "",
        f"- Job: `{job.status}` (etapa `{job.stage}`, {job.progress} %)"
        + (f" — error: {job.error}" if job.error else ""),
        f"- Oraciones: {stats.get('sentences')}; fragmentos: {stats.get('chunks')}; "
        f"omitidos por el filtro: {stats.get('filtered_pct')} %; enviados a Gemini: {knowledge.get('chunks_sent')}; "
        f"sin respuesta: {knowledge.get('chunks_missing')}.",
        f"- Llamadas al modelo: {llm.get('requests')} solicitudes, {llm.get('api_calls')} llamadas reales, "
        f"{llm.get('cache_hits')} desde la caché, {llm.get('validation_failures')} respuestas inválidas.",
        f"- Elementos propuestos: {knowledge.get('elements')}; descartados por cita inexistente: "
        f"{knowledge.get('elements_dropped_bad_quote', 0)}; nodos nuevos: {knowledge.get('nodes_created', 0)}; "
        f"fusionados: {knowledge.get('nodes_merged', 0)}.",
        f"- Relaciones propuestas por el modelo: {proposed}; creadas: {created}; "
        f"descartadas por cita inexistente: {dropped} "
        f"({100 * dropped / proposed:.1f} %)"
        if proposed
        else "- Relaciones propuestas por el modelo: 0",
        f"- Otras descartadas: tipo no permitido {knowledge.get('relations_dropped_bad_type', 0)}, "
        f"elemento desconocido {knowledge.get('relations_dropped_unknown_element', 0)}, "
        f"a sí mismo {knowledge.get('relations_dropped_self', 0)}; segunda pasada: "
        f"{knowledge.get('second_pass_pairs_proposed', 0)} pares, {knowledge.get('second_pass_pairs_related', 0)} "
        "relacionados según el modelo.",
        "",
        "## Nodos del documento por tipo",
        "",
        "| Tipo | Nodos |",
        "|---|---|",
        *[f"| {t} | {n} |" for t, n in sorted(node_types.items())],
        "",
        "## Relaciones del documento por tipo",
        "",
        "| Tipo | Relaciones |",
        "|---|---|",
        *[f"| {t} | {n} |" for t, n in sorted(rel_types.items())],
        "",
        "## 10 relaciones de ejemplo",
        "",
    ]
    for r in sorted(doc_relations, key=lambda r: (-r.confidence, r.id))[:10]:
        quotes = "; ".join(f"p. {e.page}: «{e.quote}»" for e in r.evidences if e.document_id == doc.id)
        lines.append(
            f"- **{r.source.name}** ({r.source.type}) —{r.type}→ **{r.target.name}** ({r.target.type}), "
            f"{r.origin}, confianza {r.confidence:.2f}. {r.explanation} Evidencia: {quotes}"
        )
    totals = graph_counts(session)
    lines += ["", f"Grafo completo en la base: nodos {totals['nodes']}; relaciones {totals['relations']}.", ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", default="tecnm_cap12_residencia")
    args = parser.parse_args()
    settings = get_settings()
    if not settings.llm_configured:
        print("GEMINI_API_KEY está vacía: configúrala en backend/.env")
        return 1
    pdf = find_pdf(settings.raw_dir, args.source)
    factory = get_session_factory()
    doc_id = str(uuid.uuid5(NAMESPACE, args.source))
    job_id = str(uuid.uuid4())
    with factory() as session:
        if session.get(Document, doc_id) is None:
            session.add(Document(id=doc_id, title=args.source, source_type="pdf", filename=pdf.name, page_count=0))
        session.add(Job(id=job_id, document_id=doc_id))
        session.commit()
    print(f"Procesando {pdf.name} (documento {doc_id})…")
    run_job(factory, job_id, Source(title=args.source, pdf_path=pdf, filename=pdf.name), Pipeline(settings))
    with factory() as session:
        job, doc = session.get(Job, job_id), session.get(Document, doc_id)
        text = report(session, doc, job, args.source)
    out = settings.reports_dir / "day4" / f"e2e_{args.source}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text)
    print(f"Reporte: {out.relative_to(settings.reports_dir.parent).as_posix()}")
    return 0 if job.status == "done" else 1


if __name__ == "__main__":
    raise SystemExit(main())
