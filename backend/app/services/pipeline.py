"""Processing of one document inside a job (DECISIONS §1, ARCHITECTURE "Flujo de procesamiento").

ingest -> save -> chunk embeddings to Chroma -> classifier + chunk filter -> extraction (whole chunks, several per
call) -> knowledge engine -> second pass -> stats. The job row is committed at every stage, so `GET /jobs/{id}`
shows the stage and progress. Jobs run one at a time (a lock): node fusion reads and writes the whole graph."""

from __future__ import annotations

import logging
import threading
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models import Chunk, Document, Evidence, Job, Node, Relation, Sentence
from app.services.ai.knowledge.engine import ChunkContext, build_graph, remove_orphans
from app.services.ai.knowledge.second_pass import run_condition_pass, run_second_pass, run_structure_pass
from app.services.ai.llm.base import LLMError, LLMProvider
from app.services.ai.llm.extraction import ChunkInput, extract_batch, make_batches
from app.services.ingestion.service import classify_document, ingest_pdf, ingest_text, save_ingested

log = logging.getLogger(__name__)
PROCESSING_LOCK = threading.Lock()  # one job at a time; deleting a document takes it too

# stage -> (progress at start, progress at end); see docs/ARCHITECTURE.md
STAGES = {
    "extracting": (0, 10),
    "segmenting": (10, 20),
    "embedding": (20, 40),
    "classifying": (40, 50),
    "extracting_knowledge": (50, 85),
    "linking": (85, 98),
    "saving": (98, 100),
}


class PipelineError(RuntimeError):
    """A problem with the input that the user can understand (the message goes to the job, in Spanish)."""


@dataclass
class Source:
    title: str | None = None
    pdf_path: Path | None = None
    filename: str | None = None  # original name of the upload (the stored file is <document_id>.pdf)
    text: str | None = None


class Pipeline:
    """The heavy pieces, created on first use (e5 and the classifier take seconds to load)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._load_lock = threading.Lock()
        self._loaded: dict[str, object] = {}

    def _once(self, name: str, make: Callable[[], object]) -> object:
        """Build each heavy piece once, even when the warm-up thread and a request ask for it at the same time
        (`cached_property` has no lock since Python 3.12: e5 would be loaded, and Chroma opened, twice)."""
        with self._load_lock:
            if name not in self._loaded:
                self._loaded[name] = make()
            return self._loaded[name]

    @property
    def embedder(self):
        from app.services.ai.embeddings.e5 import E5Embedder

        return self._once("embedder", E5Embedder)

    @property
    def classifier(self):
        from app.services.ai.neural_network.classifier import SentenceClassifier

        return self._once("classifier", SentenceClassifier.load)  # embeds with its own encoder (metadata), not e5-small

    @property
    def store(self):
        from app.services.ai.rag.store import ChromaStore

        return self._once("store", lambda: ChromaStore(self.settings.chroma_dir))

    def warm_up(self) -> None:
        """Load what the first question needs (e5 takes ~12 s, Chroma ~1 s), then the classifier a new document
        needs, before anyone asks for them."""
        from app.services.ai.embeddings.e5 import QUERY_PREFIX

        self.embedder.embed(["warm up"], prefix=QUERY_PREFIX)
        self.store.chunks.count()
        if self.settings.llm_configured:
            self.provider()
        self.classifier  # noqa: B018 - loading it is the point

    def provider(self) -> LLMProvider:
        from app.services.ai.llm.gemini import GeminiProvider

        return GeminiProvider.from_settings(self.settings)  # GEMINI_MODEL (Lite) for development, DECISIONS §5


def _set(session: Session, job: Job, stage: str, fraction: float = 0.0) -> None:
    start, end = STAGES[stage]
    job.status, job.stage = "processing", stage
    job.progress = int(start + (end - start) * min(max(fraction, 0.0), 1.0))
    session.commit()


def run_job(session_factory: Callable[[], Session], job_id: str, source: Source, pipeline) -> None:
    """Entry point of the background task. Never raises: errors end in the job row, without secrets."""
    with PROCESSING_LOCK, session_factory() as session:
        job = session.get(Job, job_id)
        if job is None:  # the document was deleted while the job waited for its turn
            log.warning("job %s has no row: skipped", job_id)
            return
        try:
            process_document(session, job, source, pipeline)
            job.status, job.stage, job.progress, job.error = "done", "saving", 100, None
            session.commit()
        except Exception as exc:  # noqa: BLE001 - the job must always end with a status
            session.rollback()
            if isinstance(exc, PipelineError | LLMError):
                message = str(exc)
            else:
                log.exception("job %s failed", job_id)
                message = f"Error interno al procesar el documento ({type(exc).__name__})"
            job = session.get(Job, job_id)
            if job is not None:
                job.status, job.error = "error", message
                session.commit()


INTERRUPTED = "El servidor se reinició mientras se procesaba el documento; vuelve a subirlo"


def fail_interrupted_jobs(session_factory: Callable[[], Session]) -> int:
    """At startup: jobs run inside the server process, so a `pending` or `processing` job left by a previous run
    will never finish. Mark them as errors so the app stops waiting. Assumes a single server process."""
    with session_factory() as session:
        jobs = list(session.scalars(select(Job).where(Job.status.in_(("pending", "processing")))))
        for job in jobs:
            job.status, job.error = "error", INTERRUPTED
        session.commit()
    if jobs:
        log.warning("%d interrupted job(s) marked as error", len(jobs))
    return len(jobs)


def _chunk_contexts(session: Session, document_id: str) -> tuple[list[Chunk], list[ChunkContext], dict]:
    sentences = list(
        session.scalars(select(Sentence).where(Sentence.document_id == document_id).order_by(Sentence.ordinal))
    )
    by_ordinal = {s.ordinal: s for s in sentences}
    chunks = list(session.scalars(select(Chunk).where(Chunk.document_id == document_id).order_by(Chunk.ordinal)))
    contexts = [
        ChunkContext(
            id=c.id,
            document_id=document_id,
            text=c.text,
            page_start=c.page_start,
            sentences=[(by_ordinal[o].text, by_ordinal[o].page) for o in range(c.sentence_start, c.sentence_end + 1)],
        )
        for c in chunks
    ]
    return chunks, contexts, by_ordinal


def process_document(session: Session, job: Job, source: Source, pipeline) -> dict:
    doc_id = job.document_id

    # 1-2. text, sentences and chunks
    _set(session, job, "extracting")
    if source.pdf_path is not None:
        result = ingest_pdf(source.pdf_path, title=source.title)
    else:
        result = ingest_text(source.text or "", title=source.title or "Texto pegado")
    _set(session, job, "segmenting")
    if not result.units:
        raise PipelineError("El documento no tiene texto seleccionable (los PDF escaneados no se procesan)")
    if source.filename:
        result.filename = source.filename
    save_ingested(session, result, document_id=doc_id)
    removed = remove_orphans(session)  # nodes and relations whose only evidence was the old version
    session.commit()

    # 3. chunk embeddings to Chroma (RAG)
    _set(session, job, "embedding")
    chunks, contexts, by_ordinal = _chunk_contexts(session, doc_id)
    doc = session.get(Document, doc_id)
    vectors = pipeline.embedder.embed([c.text for c in chunks])
    metas = []
    for c in chunks:
        refs = [
            by_ordinal[o].section_ref for o in range(c.sentence_start, c.sentence_end + 1) if by_ordinal[o].section_ref
        ]
        metas.append(
            {
                "document_id": doc_id,
                "document": doc.title,
                "title": doc.title,
                "page_start": c.page_start,
                "page_end": c.page_end,
                "section_title": c.section_title or "",
                "section_ref": refs[0] if refs else "",
            }
        )
    pipeline.store.replace_document_chunks(doc_id, [c.id for c in chunks], [c.text for c in chunks], vectors, metas)
    pipeline.store.delete_nodes(sorted(removed))

    # 4. classifier + chunk filter
    _set(session, job, "classifying")
    filter_stats = classify_document(session, doc_id, pipeline.classifier)
    session.commit()

    # 5. extraction of the chunks that pass the filter, whole, with class hints (DECISIONS §15.1)
    _set(session, job, "extracting_knowledge")
    inputs = [
        ChunkInput(
            key=c.id,
            sentences=[(by_ordinal[o].predicted_label or "OTHER", by_ordinal[o].text) for o in range(c.sentence_start, c.sentence_end + 1)],
            section_title=c.section_title,
        )
        for c in chunks
        if c.sent_to_llm
    ]  # fmt: skip
    provider = pipeline.provider()
    extractions, missing, batches = {}, [], make_batches(inputs)
    for i, batch in enumerate(batches, start=1):
        part = extract_batch(provider, batch)
        extractions.update(part.by_chunk)
        missing.extend(part.missing)
        _set(session, job, "extracting_knowledge", i / len(batches))

    # 6. knowledge engine and second pass
    _set(session, job, "linking")
    index = pipeline.store.load_node_index()
    graph = build_graph(session, contexts, extractions, pipeline.embedder, index)
    pipeline.store.add_nodes(graph.new_nodes)
    session.commit()
    _set(session, job, "linking", 0.5)
    # each pass is committed on its own: a long model call must not keep the database locked for the API, and the
    # progress moves while the three passes (the slowest part, paced by the RPM limit) run
    second = run_second_pass(session, provider, graph, contexts, doc_id)
    _set(session, job, "linking", 0.7)
    conditions = run_condition_pass(session, provider, graph, contexts, doc_id)
    _set(session, job, "linking", 0.85)
    structure = run_structure_pass(session, provider, graph, contexts, doc_id)
    session.commit()

    # 7. stats
    _set(session, job, "saving")
    stats = Counter(graph.stats) + Counter({f"second_pass_{k}": v for k, v in second.items()})
    stats += Counter({f"condition_pass_{k}": v for k, v in conditions.items()})
    stats += Counter({f"structure_pass_{k}": v for k, v in structure.items()})
    doc_nodes = session.scalar(
        select(func.count(func.distinct(Evidence.node_id))).where(Evidence.document_id == doc_id)
    )
    doc_relations = session.scalar(
        select(func.count(func.distinct(Evidence.relation_id))).where(Evidence.document_id == doc_id)
    )
    knowledge = {
        **dict(stats),
        "chunks_sent": len(inputs),
        "chunks_missing": len(missing),
        "llm": provider.stats.as_dict(),
    }
    doc.stats = {
        **doc.stats,
        "filtered_pct": round(100 * filter_stats["chunks_skipped"] / max(filter_stats["chunks"], 1), 1),
        "nodes": doc_nodes,
        "relations": doc_relations,
        "relations_dropped_bad_quote": stats["relations_dropped_bad_quote"]
        + stats["second_pass_relations_dropped_bad_quote"]
        + stats["condition_pass_relations_dropped_bad_quote"]
        + stats["structure_pass_relations_dropped_bad_quote"],
        "knowledge": knowledge,
    }
    session.commit()
    return doc.stats


def graph_counts(session: Session) -> dict:
    """Total nodes and relations by type (for reports)."""
    return {
        "nodes": dict(session.execute(select(Node.type, func.count()).group_by(Node.type)).all()),
        "relations": dict(session.execute(select(Relation.type, func.count()).group_by(Relation.type)).all()),
    }
