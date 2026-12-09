"""Ingestion entry points: PDF or pasted text -> sentences + chunks -> SQLite (DECISIONS §2)."""

from __future__ import annotations

import re
import uuid
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

import numpy as np
import pymupdf
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Chunk, Document, Sentence
from app.services.ai.neural_network.data import CLASSES
from app.services.ai.neural_network.filtering import chunk_goes_to_llm

from .chunking import ChunkSpec, build_chunks
from .cleaning import clean_pages
from .noise import is_noise
from .segmentation import SectionSlice, Unit, segment


@dataclass
class IngestResult:
    title: str
    source_type: str  # "pdf" | "text"
    filename: str | None
    page_count: int
    units: list[Unit]
    chunks: list[ChunkSpec]
    stats: dict = field(default_factory=dict)
    noise: list[tuple[bool, str | None]] | None = None  # `noise_flags(units)`, computed once by the ingest


def extract_pdf_pages(path: Path) -> list[list[str]]:
    """Text blocks per page, in reading order (text PDFs only; no OCR in the MVP)."""
    with pymupdf.open(path) as doc:
        return [[b[4] for b in page.get_text("blocks", sort=True) if b[6] == 0] for page in doc]


def text_to_pages(text: str) -> list[list[str]]:
    """Pasted text has no pages: one page whose blocks are the paragraphs."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if re.search(r"\n\s*\n", text):
        blocks = re.split(r"\n\s*\n", text)
    else:
        blocks = text.split("\n")  # no blank lines: every line is its own block
    return [[b for b in blocks if b.strip()]]


def _process(pages: list[list[str]], section: SectionSlice | None) -> tuple[list[Unit], list[ChunkSpec]]:
    units = segment(clean_pages(pages), section)
    return units, build_chunks(units)


def noise_flags(units: list[Unit]) -> list[tuple[bool, str | None]]:
    return [is_noise(u.text, is_list_unit=u.is_list_unit, list_intro=u.list_intro) for u in units]


def _stats(units: list[Unit], chunks: list[ChunkSpec], flags: list[tuple[bool, str | None]]) -> dict:
    return {
        "sentences": len(units),
        "noise": sum(flag for flag, _ in flags),
        "chunks": len(chunks),
        "list_units": sum(u.is_list_unit for u in units),
        "with_section_ref": sum(u.section_ref is not None for u in units),
    }


def ingest_pdf(path: Path, *, title: str | None = None, section: SectionSlice | None = None) -> IngestResult:
    pages = extract_pdf_pages(path)
    units, chunks = _process(pages, section)
    flags = noise_flags(units)
    return IngestResult(
        title=title or path.stem,
        source_type="pdf",
        filename=path.name,
        page_count=len(pages),
        units=units,
        chunks=chunks,
        stats=_stats(units, chunks, flags),
        noise=flags,
    )


def ingest_text(text: str, *, title: str = "Texto pegado") -> IngestResult:
    units, chunks = _process(text_to_pages(text), None)
    flags = noise_flags(units)
    return IngestResult(
        title=title,
        source_type="text",
        filename=None,
        page_count=1,
        units=units,
        chunks=chunks,
        stats=_stats(units, chunks, flags),
        noise=flags,
    )


CORPUS_STATS = ("source_id", "domain", "split")  # set by ingest_corpus.py; the dataset builder reads them


def save_ingested(
    session: Session,
    result: IngestResult,
    *,
    document_id: str | None = None,
    extra_stats: dict | None = None,
) -> Document:
    """Persist a result. If `document_id` already exists its sentences and chunks are replaced (idempotent
    re-ingestion); the document row itself is kept, so its jobs survive. The evidences of the old chunks go with
    them (ON DELETE CASCADE); the knowledge engine removes the nodes and relations left without evidence."""
    doc_id = document_id or str(uuid.uuid4())
    namespace = uuid.UUID(doc_id)
    doc = session.get(Document, doc_id)
    # a corpus document keeps where it comes from when it is re-ingested without `extra_stats` (day 4 e2e, the API)
    corpus = {k: v for k, v in (doc.stats or {}).items() if k in CORPUS_STATS} if doc is not None else {}
    if doc is not None:
        session.execute(delete(Sentence).where(Sentence.document_id == doc_id))
        session.execute(delete(Chunk).where(Chunk.document_id == doc_id))
        session.expire(doc, ["sentences", "chunks"])
    else:
        doc = Document(id=doc_id)
        session.add(doc)
    doc.title = result.title
    doc.source_type = result.source_type
    doc.filename = result.filename
    doc.page_count = result.page_count
    doc.stats = {**result.stats, **corpus, **(extra_stats or {})}
    session.flush()
    flags = result.noise if result.noise is not None else noise_flags(result.units)
    session.add_all(
        Sentence(
            id=str(uuid.uuid5(namespace, f"s{i}")),
            document_id=doc_id,
            ordinal=i,
            text=u.text,
            page=u.page,
            section_ref=u.section_ref,
            section_title=u.section_title,
            is_list_unit=u.is_list_unit,
            list_intro=u.list_intro,
            is_noise=noisy,
            noise_reason=reason,
            sent_to_llm=not noisy,  # noise is treated as OTHER without going through the network
        )
        for i, (u, (noisy, reason)) in enumerate(zip(result.units, flags))
    )
    session.add_all(
        Chunk(
            id=str(uuid.uuid5(namespace, f"c{i}")),
            document_id=doc_id,
            ordinal=i,
            text=c.text,
            sentence_start=c.sentence_start,
            sentence_end=c.sentence_end,
            page_start=c.page_start,
            page_end=c.page_end,
            section_title=c.section_title,
        )
        for i, c in enumerate(result.chunks)
    )
    session.flush()
    return doc


class _Classifier(Protocol):
    threshold: float

    def predict_proba(self, texts: list[str]) -> np.ndarray: ...


def classify_document(session: Session, document_id: str, classifier: _Classifier) -> dict:
    """Run the network over the sentences of a document and apply the chunk filter (DECISIONS §3).

    Noise is OTHER without going through the network. Each non-noise sentence gets `predicted_label` and
    `confidence`; each chunk gets `sent_to_llm = false` only if all its sentences are noise or OTHER with
    probability >= the classifier threshold. Returns the filter statistics (also stored in `documents.stats`)."""
    sentences = list(
        session.scalars(select(Sentence).where(Sentence.document_id == document_id).order_by(Sentence.ordinal))
    )
    clean = [s for s in sentences if not s.is_noise]
    probs = classifier.predict_proba([s.text for s in clean])
    p_other = {s.ordinal: 1.0 for s in sentences if s.is_noise}
    other = CLASSES.index("OTHER")
    for s, p in zip(clean, probs, strict=True):
        s.predicted_label, s.confidence = CLASSES[int(p.argmax())], float(p.max())
        p_other[s.ordinal] = float(p[other])
    for s in sentences:
        if s.is_noise:
            s.predicted_label, s.confidence = "OTHER", None
    chunks = list(session.scalars(select(Chunk).where(Chunk.document_id == document_id).order_by(Chunk.ordinal)))
    noise = {s.ordinal: s.is_noise for s in sentences}
    for c in chunks:
        ordinals = [o for o in range(c.sentence_start, c.sentence_end + 1) if o in noise]
        c.sent_to_llm = chunk_goes_to_llm(
            [noise[o] for o in ordinals], [p_other[o] for o in ordinals], classifier.threshold
        )
    stats = {
        "threshold": classifier.threshold,
        "predicted": dict(Counter(s.predicted_label for s in sentences)),
        "chunks": len(chunks),
        "chunks_skipped": sum(not c.sent_to_llm for c in chunks),
    }
    doc = session.get(Document, document_id)
    doc.stats = {**doc.stats, "filter": stats}
    session.flush()
    return stats
