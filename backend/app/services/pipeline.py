"""Processing of one document inside a job (DECISIONS §1, ARCHITECTURE "Flujo de procesamiento").

ingest -> save -> chunk embeddings to Chroma -> classifier + chunk filter -> extraction (whole chunks, several per
call) -> knowledge engine -> second pass -> stats. The job row is committed at every stage, so `GET /jobs/{id}`
shows the stage and progress. Jobs run one at a time (a lock): node fusion reads and writes the whole graph."""

from __future__ import annotations

import logging
import queue
import threading
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.core.config import Settings, get_settings
from app.models import Chunk, Document, Evidence, Job, Node, Relation, Sentence
from app.services.ai.knowledge.engine import ChunkContext, build_graph, remove_orphans
from app.services.ai.knowledge.second_pass import run_condition_pass, run_second_pass, run_structure_pass
from app.services.ai.llm.base import LLMError, LLMProvider
from app.services.ai.llm.extraction import ChunkInput, extract_batch, make_batches
from app.services.ingestion.service import classify_document, ingest_pdf, ingest_text, save_ingested

log = logging.getLogger(__name__)
PROCESSING_LOCK = threading.Lock()  # one job at a time; deleting a document takes it too


class JobQueue:
    """One worker thread that runs the jobs in the order they arrive.

    Jobs used to be FastAPI background tasks: each one waiting for `PROCESSING_LOCK` kept a thread of the pool the
    endpoints share, so uploading a few documents in a row froze `/health` and the polling of the app. Here the
    waiting jobs are just entries of a queue. The thread is a daemon: closing the server never waits for a job (a
    job cut off is marked as an error at the next start, `fail_interrupted_jobs`)."""

    def __init__(self) -> None:
        self._items: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self._start_lock = threading.Lock()

    def start(self) -> None:
        with self._start_lock:
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._work, name="job-worker", daemon=True)
                self._thread.start()

    def submit(self, fn: Callable[..., None], *args) -> None:
        self.start()  # also when the app was not started by uvicorn (scripts, tests)
        self._items.put((fn, args))

    def stop(self, timeout: float = 2.0) -> None:
        with self._start_lock:
            thread, self._thread = self._thread, None
        if thread is not None:
            self._items.put(None)
            thread.join(timeout)

    def _work(self) -> None:
        while True:
            item = self._items.get()
            if item is None:
                return
            fn, args = item
            try:
                fn(*args)
            except Exception:  # noqa: BLE001 - one job must never kill the worker (run_job already reports its own)
                log.exception("job worker: unexpected error")


JOBS = JobQueue()
EMBED_STEP = 32  # chunks embedded between two progress updates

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
        self.classifier.embedder.embed(["warm up"])  # its own encoder (e5-large) is the slowest thing to load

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
            _mark_error(session_factory, job_id, message)


def _mark_error(session_factory: Callable[[], Session], job_id: str, message: str) -> None:
    """Write the error in the job row. If even that fails (the database stayed locked, the disk is full), try again
    a few times on a fresh session: a job left as "processing" blocks retrying or deleting its document for good."""
    for attempt in range(3):
        try:
            with session_factory() as session:
                job = session.get(Job, job_id)
                if job is not None:
                    job.status, job.error = "error", message
                    session.commit()
            return
        except Exception:  # noqa: BLE001
            log.exception("job %s: could not save its error (attempt %d)", job_id, attempt + 1)
            time.sleep(1.0 * (attempt + 1))


INTERRUPTED = "El servidor se reinició mientras se procesaba el documento; usa «Procesar de nuevo»"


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
    max_pages = get_settings().max_pages
    if result.page_count > max_pages:
        raise PipelineError(f"El PDF tiene {result.page_count} páginas y el máximo es {max_pages}: súbelo por partes")
    if source.filename:
        result.filename = source.filename
    # a retry must not throw the owner's decisions away, not even when the retry itself fails halfway: the ones saved
    # by an earlier run that did not finish are kept in the document until a run reapplies them
    previous = session.get(Document, doc_id)
    reviews = {
        **{tuple(item[:5]): item[5] for item in ((previous.stats or {}).get(PENDING_REVIEWS, []) if previous else [])},
        **snapshot_reviews(session, doc_id),
    }
    save_ingested(session, result, document_id=doc_id)
    if reviews:
        saved = session.get(Document, doc_id)
        saved.stats = {**saved.stats, PENDING_REVIEWS: [[*key, status] for key, status in reviews.items()]}
    removed = remove_orphans(session)  # nodes and relations whose only evidence was the old version
    session.commit()

    # 3. chunk embeddings to Chroma (RAG)
    _set(session, job, "embedding")
    chunks, contexts, by_ordinal = _chunk_contexts(session, doc_id)
    doc = session.get(Document, doc_id)
    texts = [c.text for c in chunks]
    parts = []
    for start in range(0, len(texts), EMBED_STEP):  # by steps, so a big PDF moves the progress bar
        parts.append(pipeline.embedder.embed(texts[start : start + EMBED_STEP]))
        _set(session, job, "embedding", min((start + EMBED_STEP) / len(texts), 1.0) * 0.9)
    vectors = np.vstack(parts) if parts else pipeline.embedder.embed([])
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
    split_batches = unknown_fragments = 0
    first_error = None
    for i, batch in enumerate(batches, start=1):
        part = extract_batch(provider, batch)
        extractions.update(part.by_chunk)
        missing.extend(part.missing)
        split_batches += part.splits
        unknown_fragments += part.unknown_fragments
        first_error = first_error or part.error
        _set(session, job, "extracting_knowledge", i / len(batches))
    if inputs and not extractions and first_error is not None:
        raise first_error  # nothing at all was answered: that is a failure of the model, not of one batch

    # 6. knowledge engine and second pass
    _set(session, job, "linking")
    index = pipeline.store.load_node_index()
    stale = set(index.ids) - set(session.scalars(select(Node.id)))  # vectors of nodes that no longer exist
    if stale:
        index.remove(stale)
        pipeline.store.delete_nodes(sorted(stale))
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
    kept = reapply_reviews(session, doc_id, reviews)
    doc.stats = {k: v for k, v in doc.stats.items() if k != PENDING_REVIEWS}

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
        **kept,
        "chunks_sent": len(inputs),
        "chunks_missing": len(missing),
        "extraction_batches_split": split_batches,
        "extraction_unknown_fragments": unknown_fragments,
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


ReviewKey = tuple[str, str, str, str, str]
PENDING_REVIEWS = "pending_reviews"  # in the stats of a document whose processing has not finished


def snapshot_reviews(session: Session, document_id: str) -> dict[ReviewKey, str]:
    """The human decisions (ACCEPTED / REJECTED) on the relations this document supports, before it is processed
    again. The ids of nodes and relations change on a new run, so the key is what a person would recognize: the
    normalized name and type of both ends and the type of the relation."""
    source, target = aliased(Node), aliased(Node)
    rows = session.execute(
        select(source.normalized_name, source.type, target.normalized_name, target.type, Relation.type, Relation.status)
        .select_from(Relation)
        .join(source, Relation.source_id == source.id)
        .join(target, Relation.target_id == target.id)
        .where(
            Relation.status != "PROPOSED",
            Relation.id.in_(select(Evidence.relation_id).where(Evidence.document_id == document_id)),
        )
    )
    return {(*row[:5],): row[5] for row in rows}


def reapply_reviews(session: Session, document_id: str, reviews: dict[ReviewKey, str]) -> dict[str, int]:
    """Give the relations of the new graph the decision their equivalent had. Returns how many were kept and how
    many decisions found no relation (the new run did not produce it again)."""
    if not reviews:
        return {"reviews_kept": 0, "reviews_lost": 0}
    source, target = aliased(Node), aliased(Node)
    rows = session.execute(
        select(Relation, source.normalized_name, source.type, target.normalized_name, target.type)
        .join(source, Relation.source_id == source.id)
        .join(target, Relation.target_id == target.id)
        .where(Relation.id.in_(select(Evidence.relation_id).where(Evidence.document_id == document_id)))
    ).all()
    seen: set[ReviewKey] = set()
    for relation, s_name, s_type, t_name, t_type in rows:
        key = (s_name, s_type, t_name, t_type, relation.type)
        if key in reviews:
            seen.add(key)
            if relation.status == "PROPOSED":
                relation.status = reviews[key]
    session.commit()
    return {"reviews_kept": len(seen), "reviews_lost": len(reviews) - len(seen)}


def graph_counts(session: Session) -> dict:
    """Total nodes and relations by type (for reports)."""
    return {
        "nodes": dict(session.execute(select(Node.type, func.count()).group_by(Node.type)).all()),
        "relations": dict(session.execute(select(Relation.type, func.count()).group_by(Relation.type)).all()),
    }
