"""Upload a PDF or pasted text and follow its job (DECISIONS §10, §15.10; docs/API_CONTRACT.md)."""

from __future__ import annotations

import uuid
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.database import get_session_factory
from app.models import Document, Job
from app.services.pipeline import Pipeline, Source, run_job

router = APIRouter()

MAX_PDF_BYTES = 20 * 1024 * 1024  # §15.10


@lru_cache
def get_pipeline() -> Pipeline:
    return Pipeline(get_settings())


class Accepted(BaseModel):
    document_id: str
    job_id: str


class TextIn(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    text: str = Field(min_length=1)


class JobOut(BaseModel):
    id: str
    document_id: str
    status: str
    stage: str | None
    progress: int
    error: str | None


def _create(
    factory: sessionmaker[Session], tasks: BackgroundTasks, pipeline, *, title: str, source_type: str,
    filename: str | None, source: Source, document_id: str,
) -> Accepted:  # fmt: skip
    job_id = str(uuid.uuid4())
    with factory() as session:
        session.add(Document(id=document_id, title=title, source_type=source_type, filename=filename, page_count=0))
        session.add(Job(id=job_id, document_id=document_id, status="pending", progress=0))
        session.commit()
    tasks.add_task(run_job, factory, job_id, source, pipeline)
    return Accepted(document_id=document_id, job_id=job_id)


@router.post("/documents", status_code=202, response_model=Accepted)
async def upload_pdf(
    tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: str | None = Form(default=None),
    settings: Settings = Depends(get_settings),
    factory: sessionmaker[Session] = Depends(get_session_factory),
    pipeline=Depends(get_pipeline),
) -> Accepted:
    data = await file.read(MAX_PDF_BYTES + 1)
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
        factory, tasks, pipeline, title=title, source_type="pdf", filename=name,
        source=Source(title=title, pdf_path=path, filename=name), document_id=document_id,
    )  # fmt: skip


@router.post("/documents/text", status_code=202, response_model=Accepted)
def upload_text(
    body: TextIn,
    tasks: BackgroundTasks,
    factory: sessionmaker[Session] = Depends(get_session_factory),
    pipeline=Depends(get_pipeline),
) -> Accepted:
    if not body.text.strip():
        raise HTTPException(422, "El texto está vacío")
    title = (body.title or "").strip() or "Texto pegado"
    return _create(
        factory, tasks, pipeline, title=title, source_type="text", filename=None,
        source=Source(title=title, text=body.text), document_id=str(uuid.uuid4()),
    )  # fmt: skip


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: str, factory: sessionmaker[Session] = Depends(get_session_factory)) -> JobOut:
    with factory() as session:
        job = session.get(Job, job_id)
        if job is None:
            raise HTTPException(404, "El job no existe")
        return JobOut.model_validate(job, from_attributes=True)
