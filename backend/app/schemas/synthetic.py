"""Schema of the synthetic-sentence generator (DECISIONS §4). Validated before use."""

from __future__ import annotations

from pydantic import BaseModel


class SyntheticBatch(BaseModel):
    sentences: list[str]
