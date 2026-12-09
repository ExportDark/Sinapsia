"""POST /ask: question -> answer with references (DECISIONS §8; docs/API_CONTRACT.md)."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, sessionmaker

from app.api.documents import get_pipeline
from app.core.database import get_session_factory
from app.core.validation import CleanStr
from app.models import Document
from app.services.ai.llm.base import LLMError
from app.services.ai.rag.answer import ask

ASK_BUDGET_SECONDS = 45.0  # under the 90 s the app waits for an answer
router = APIRouter()


class AskIn(BaseModel):
    question: CleanStr = Field(min_length=1, max_length=1000)
    document_id: str | None = None


class ReferenceOut(BaseModel):
    document_id: str
    document_title: str
    page: int
    chunk_id: str
    quote: str


class AskOut(BaseModel):
    answer: str
    references: list[ReferenceOut]
    nodes: list[str]
    has_evidence: bool


@router.post("/ask", response_model=AskOut)
def post_ask(
    body: AskIn,
    factory: sessionmaker[Session] = Depends(get_session_factory),
    pipeline=Depends(get_pipeline),
) -> AskOut:
    if not body.question.strip():
        raise HTTPException(422, "La pregunta está vacía")
    with factory() as session:
        if body.document_id is not None and session.get(Document, body.document_id) is None:
            raise HTTPException(404, "El documento no existe")
        try:
            provider = pipeline.provider()
            provider.deadline = time.monotonic() + ASK_BUDGET_SECONDS  # a question is not worth minutes of retries
            result = ask(session, pipeline.store, pipeline.embedder, provider, body.question, body.document_id)
        except LLMError as exc:  # no key, quota spent, or the model kept failing: the message has no secrets
            raise HTTPException(503, str(exc)) from None
    return AskOut(
        answer=result.answer,
        references=[ReferenceOut(**vars(r)) for r in result.references],
        nodes=result.nodes,
        has_evidence=result.has_evidence,
    )
