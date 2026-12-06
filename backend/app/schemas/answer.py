"""Schema of answer_question (DECISIONS §5, §8). Validated before use."""

from __future__ import annotations

from pydantic import BaseModel


class Citation(BaseModel):
    fragment: int  # number of the fragment inside the prompt (1..N)
    quote: str  # verbatim from that fragment


class AnswerResponse(BaseModel):
    answer: str
    has_evidence: bool
    citations: list[Citation] = []
