"""LLMProvider interface (DECISIONS §5) and call counters."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    """The model could not give a valid answer (never carries secrets)."""


class QuotaExhaustedError(LLMError):
    """The API kept answering 429 after every retry: the daily quota is probably spent."""

    def __init__(self, resets_at: datetime) -> None:
        self.resets_at = resets_at
        super().__init__(
            f"Cuota agotada (429 persistente); se reinicia hacia {resets_at:%Y-%m-%d %H:%M} (hora del Pacífico)"
        )


@dataclass
class LLMStats:
    requests: int = 0  # calls to `generate`
    api_calls: int = 0  # real network calls, retries included
    cache_hits: int = 0  # `generate` calls answered from the disk cache
    retries: int = 0  # extra attempts after a transient error or an invalid answer
    validation_failures: int = 0  # answers that did not validate against the Pydantic schema

    def as_dict(self) -> dict[str, int]:
        return asdict(self)


class LLMProvider(ABC):
    """A language model that answers a prompt with an object validated by Pydantic."""

    def __init__(self) -> None:
        self.stats = LLMStats()
        # time.monotonic() after which a call must not keep retrying (an interactive question: the person is waiting)
        self.deadline: float | None = None

    @abstractmethod
    def generate(self, prompt: str, response_model: type[T]) -> T:
        """Return the model's answer to `prompt` as a validated `response_model`."""
