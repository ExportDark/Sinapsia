"""Schemas of the labeling task (DECISIONS §3 and §5). Everything the LLM returns is validated here."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class Label(str, Enum):
    """The five classes of the sentence classifier (DECISIONS §3)."""

    RULE = "RULE"
    CONDITION = "CONDITION"
    PROCESS = "PROCESS"
    EXCEPTION = "EXCEPTION"
    OTHER = "OTHER"


class LLMLabel(BaseModel):
    """One answer of the model. `id` is the position of the sentence inside the prompt (1..N)."""

    id: int
    label: Label


class LabelBatchResponse(BaseModel):
    labels: list[LLMLabel]


class LabelItem(BaseModel):
    """Result of `label_batch`: the caller's own sentence id and its class."""

    id: str
    label: Label
