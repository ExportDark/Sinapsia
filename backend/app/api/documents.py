"""Upload a PDF or pasted text and follow its job (DECISIONS §10, §15.10; docs/API_CONTRACT.md)."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.database import get_session_factory
from app.core.limits import MAX_PDF_BYTES, MAX_TEXT_BYTES
from app.core.validation import CleanStr
from app.models import Document, Job
from app.services.ai.knowledge.engine import remove_orphans
from app.services.pipeline import JOBS, PROCESSING_LOCK, JobQueue, Pipeline, Source, run_job

router = APIRouter()

MULTIPART_OVERHEAD = 64 * 1024  # the form around the file in Content-Length
MAX_TITLE_CHARS = 300


def get_job_queue() -> JobQueue:
    return JOBS


@lru_cache
def get_pipeline() -> Pipeline:
    return Pipeline(get_settings())


class Accepted(BaseModel):
    document_id: str
    job_id: str


class TextIn(BaseModel):
    title: CleanStr | None = Field(default=None, max_length=MAX_TITLE_CHARS)
    text: CleanStr = Field(min_length=1)


class JobOut(BaseModel):
    id: str
    document_id: str
    status: str
    stage: str | None
    progress: int
    error: str | None


log = logging.getLogger(__name__)
ACTIVE = ("pending", "processing")


def _enqueue(
    factory: sessionmaker[Session], jobs: JobQueue, pipeline, source: Source, document_id: str,
    new_document: Document | None = None,
) -> Accepted:  # fmt: skip
    job_id = str(uuid.uuid4())
    with factory() as session:
        if new_document is not None:
            session.add(new_document)
        session.add(Job(id=job_id, document_id=document_id, status="pending", progress=0))
        try:
            session.commit()
        except IntegrityError:  # another request got there first (two taps on "Reintentar") or the document is gone
            session.rollback()
            raise HTTPException(409, "El documento todavía se está procesando o ya no existe") from None
    jobs.submit(run_job, factory, job_id, source, pipeline)
    return Accepted(document_id=document_id, job_id=job_id)


def _create(
    factory: sessionmaker[Session], jobs: JobQueue, pipeline, *, title: str, source_type: str,
    filename: str | None, source: Source, document_id: str,
) -> Accepted:  # fmt: skip
    document = Document(id=document_id, title=title, source_type=source_type, filename=filename, page_count=0)
    return _enqueue(factory, jobs, pipeline, source, document_id, new_document=document)


def corpus_pdf(settings: Settings, document: Document) -> Path | None:
    """The PDF of a corpus document: `data/raw/<split>/<domain>/<source_id>.pdf` (what `ingest_corpus.py` read).
    The names come from the stats of the document; one that tries to leave `raw_dir` is ignored."""
    stats = document.stats or {}
    parts = [stats.get(key) for key in ("split", "domain", "source_id")]
    if not all(isinstance(part, str) and part for part in parts):
        return None
    raw = Path(settings.raw_dir).resolve()
    path = (raw / parts[0] / parts[1] / f"{parts[2]}.pdf").resolve()
    return path if path.is_relative_to(raw) and path.is_file() else None


def stored_source(settings: Settings, document: Document) -> Source | None:
    """The upload kept on disk for `document` (the PDF, or the pasted text), or None if it is not there."""
    uploads = Path(settings.uploads_dir)
    if document.source_type == "pdf":
        path = uploads / f"{document.id}.pdf"
        if path.exists():
            return Source(title=document.title, pdf_path=path, filename=document.filename)
        corpus = corpus_pdf(settings, document)
        return Source(title=document.title, pdf_path=corpus, filename=corpus.name) if corpus else None
    path = uploads / f"{document.id}.txt"
    return Source(title=document.title, text=path.read_text(encoding="utf-8")) if path.exists() else None


@router.post("/documents", status_code=202, response_model=Accepted)
def upload_pdf(
    request: Request,
    jobs: JobQueue = Depends(get_job_queue),
    file: UploadFile = File(...),
    title: str | None = Form(default=None, max_length=MAX_TITLE_CHARS),
    settings: Settings = Depends(get_settings),
    factory: sessionmaker[Session] = Depends(get_session_factory),
    pipeline=Depends(get_pipeline),
) -> Accepted:
    # a plain `def`: FastAPI runs it in a worker thread, so the file write and SQLite do not block the event loop
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > MAX_PDF_BYTES + MULTIPART_OVERHEAD:  # refuse before reading the body
        raise HTTPException(413, "El PDF pasa de 20 MB")
    data = file.file.read(MAX_PDF_BYTES + 1)
    if len(data) > MAX_PDF_BYTES:
        raise HTTPException(413, "El PDF pasa de 20 MB")
    if not data.startswith(b"%PDF"):
        raise HTTPException(422, "El archivo no es un PDF")
    document_id = str(uuid.uuid4())
    path = Path(settings.uploads_dir) / f"{document_id}.pdf"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    name = Path(file.filename or "documento.pdf").name
    title = (title or "").strip() or Path(name).stem
    return _create(
        factory, jobs, pipeline, title=title, source_type="pdf", filename=name,
        source=Source(title=title, pdf_path=path, filename=name), document_id=document_id,
    )  # fmt: skip


@router.post("/documents/text", status_code=202, response_model=Accepted)
def upload_text(
    body: TextIn,
    jobs: JobQueue = Depends(get_job_queue),
    settings: Settings = Depends(get_settings),
    factory: sessionmaker[Session] = Depends(get_session_factory),
    pipeline=Depends(get_pipeline),
) -> Accepted:
    if len(body.text.encode("utf-8")) > MAX_TEXT_BYTES:
        raise HTTPException(413, "El texto pasa de 2 MB")
    if not body.text.strip():
        raise HTTPException(422, "El texto está vacío")
    title = (body.title or "").strip() or "Texto pegado"
    document_id = str(uuid.uuid4())
    path = Path(settings.uploads_dir) / f"{document_id}.txt"  # kept so the document can be retried
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body.text, encoding="utf-8")
    return _create(
        factory, jobs, pipeline, title=title, source_type="text", filename=None,
        source=Source(title=title, text=body.text), document_id=document_id,
    )  # fmt: skip


@router.post("/documents/{document_id}/retry", status_code=202, response_model=Accepted)
def retry_document(
    document_id: str,
    jobs: JobQueue = Depends(get_job_queue),
    settings: Settings = Depends(get_settings),
    factory: sessionmaker[Session] = Depends(get_session_factory),
    pipeline=Depends(get_pipeline),
) -> Accepted:
    """Process the document again from its stored upload (DECISIONS §15.10), e.g. after a failed job."""
    with factory() as session:
        document = session.get(Document, document_id)
        if document is None:
            raise HTTPException(404, "El documento no existe")
        if _latest_jobs(session, document_id).get(document_id) in ACTIVE:
            raise HTTPException(409, "El documento todavía se está procesando")
        source = stored_source(settings, document)
    if source is None:
        raise HTTPException(409, "No se guardó el archivo original de este documento; vuelve a subirlo")
    return _enqueue(factory, jobs, pipeline, source, document_id)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(
    document_id: str,
    settings: Settings = Depends(get_settings),
    factory: sessionmaker[Session] = Depends(get_session_factory),
    pipeline=Depends(get_pipeline),
) -> None:
    """Delete a document and everything that only it supported (DECISIONS §15.10).

    Sentences, chunks, jobs and evidences go with the document (ON DELETE CASCADE); nodes and relations left without
    evidence are removed, in SQLite and in Chroma; the stored upload is deleted. Refused while any job runs: node
    fusion reads the whole graph."""
    if not PROCESSING_LOCK.acquire(blocking=False):
        raise HTTPException(409, "Se está procesando un documento; inténtalo cuando termine")
    try:
        with factory() as session:
            document = session.get(Document, document_id)
            if document is None:
                raise HTTPException(404, "El documento no existe")
            if (
                _latest_jobs(session, document_id).get(document_id) in ACTIVE
            ):  # queued: its job would run on a missing row
                raise HTTPException(409, "El documento todavía se está procesando")
            session.delete(document)
            session.flush()
            removed = remove_orphans(session)
            session.commit()
        # SQLite is the truth and it is committed: a failure cleaning Chroma or the disk must not turn the deletion
        # into a 500 (the person would retry on a document that is gone). Stale node vectors are purged the next
        # time a document is processed.
        try:
            pipeline.store.delete_document_chunks(document_id)
            pipeline.store.delete_nodes(sorted(removed))
        except Exception:  # noqa: BLE001
            log.warning("document %s deleted, but its vectors could not be removed", document_id, exc_info=True)
        for suffix in (".pdf", ".txt"):
            try:
                (Path(settings.uploads_dir) / f"{document_id}{suffix}").unlink(missing_ok=True)
            except OSError:
                log.warning("could not delete the upload of document %s", document_id, exc_info=True)
    finally:
        PROCESSING_LOCK.release()


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: str, factory: sessionmaker[Session] = Depends(get_session_factory)) -> JobOut:
    with factory() as session:
        job = session.get(Job, job_id)
        if job is None:
            raise HTTPException(404, "El job no existe")
        return JobOut.model_validate(job, from_attributes=True)


class DocumentSummary(BaseModel):
    id: str
    title: str
    source_type: str
    page_count: int
    created_at: datetime
    job_status: str | None  # status of the latest job
    job_id: str | None = None  # the latest job, so the app can reopen its progress
    job_error: str | None = None
    nodes: int | None = None  # from the document stats (None until processed)
    relations: int | None = None


class DocumentStats(BaseModel):
    sentences: int | None = None
    chunks: int | None = None
    filtered_pct: float | None = None
    nodes: int | None = None
    relations: int | None = None
    relations_dropped_bad_quote: int | None = None
    noise: int | None = None
    filter: dict | None = None  # classifier filter counts (predicted per class, chunks skipped)
    knowledge: dict | None = None  # engine counters and the LLM usage of the job


class DocumentDetail(BaseModel):
    id: str
    title: str
    source_type: str
    filename: str | None
    page_count: int
    stats: DocumentStats
    created_at: datetime
    job_status: str | None


def _utc(moment: datetime) -> datetime:
    """SQLite drops the time zone; the stored values are UTC."""
    return moment.replace(tzinfo=UTC) if moment.tzinfo is None else moment


def _latest_job_rows(session: Session, document_id: str | None = None) -> dict[str, Job]:
    """The most recent job of each document (of one document when `document_id` is given), in one query."""
    newest = select(Job.document_id, func.max(Job.created_at).label("at")).group_by(Job.document_id)
    if document_id is not None:
        newest = newest.where(Job.document_id == document_id)
    newest = newest.subquery()
    jobs = session.scalars(
        select(Job)
        .join(newest, (Job.document_id == newest.c.document_id) & (Job.created_at == newest.c.at))
        .order_by(Job.id)
    )
    return {job.document_id: job for job in jobs}


def _latest_jobs(session: Session, document_id: str | None = None) -> dict[str, str]:
    return {doc_id: job.status for doc_id, job in _latest_job_rows(session, document_id).items()}


@router.get("/documents", response_model=list[DocumentSummary])
def list_documents(factory: sessionmaker[Session] = Depends(get_session_factory)) -> list[DocumentSummary]:
    with factory() as session:
        jobs = _latest_job_rows(session)
        docs = session.scalars(select(Document).order_by(Document.created_at.desc()))
        return [
            DocumentSummary(
                id=d.id, title=d.title, source_type=d.source_type, page_count=d.page_count,
                created_at=_utc(d.created_at), job_status=job.status if (job := jobs.get(d.id)) else None,
                job_id=job.id if job else None, job_error=job.error if job and job.status == "error" else None,
                nodes=(d.stats or {}).get("nodes"), relations=(d.stats or {}).get("relations"),
            )
            for d in docs
        ]  # fmt: skip


@router.get("/documents/{document_id}", response_model=DocumentDetail)
def get_document(document_id: str, factory: sessionmaker[Session] = Depends(get_session_factory)) -> DocumentDetail:
    with factory() as session:
        doc = session.get(Document, document_id)
        if doc is None:
            raise HTTPException(404, "El documento no existe")
        fields = DocumentStats.model_fields
        return DocumentDetail(
            id=doc.id, title=doc.title, source_type=doc.source_type, filename=doc.filename,
            page_count=doc.page_count, stats=DocumentStats(**{k: v for k, v in (doc.stats or {}).items() if k in fields}),
            created_at=_utc(doc.created_at), job_status=_latest_jobs(session, doc.id).get(doc.id),
        )  # fmt: skip
