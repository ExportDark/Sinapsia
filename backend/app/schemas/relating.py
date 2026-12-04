"""Schema of the cross-chunk task relate_pair (DECISIONS §5, §7). Validated before use."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel

from .extraction import RelationType


class Direction(str, Enum):
    A_TO_B = "A_TO_B"
    B_TO_A = "B_TO_A"


class PairDecision(BaseModel):
    pair: int  # number of the pair inside the prompt (1..N)
    related: bool
    type: RelationType | None = None
    direction: Direction = Direction.A_TO_B
    explanation: str = ""
    confidence: float = 0.5
    quote_a: str = ""  # verbatim from the context of A
    quote_b: str = ""  # verbatim from the context of B


class RelatePairsResponse(BaseModel):
    pairs: list[PairDecision]
