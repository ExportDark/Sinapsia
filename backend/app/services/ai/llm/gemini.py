"""GeminiProvider: google-genai with structured output, disk cache, RPM limit and backoff.

The API key is read from settings only to build the client; it is never logged or stored in the
cache. Every answer is validated with Pydantic before use (CLAUDE.md).
"""

from __future__ import annotations

import random
import threading
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from functools import lru_cache
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from app.core.config import Settings

from .base import LLMError, LLMProvider, QuotaExhaustedError, T
from .cache import DiskCache

MAX_TRANSIENT_RETRIES = 5  # 429 / 5xx / network errors per attempt
MAX_INVALID_ANSWERS = 3  # answers that fail validation before giving up
RETRY_HINT = (
    "AVISO: tu respuesta anterior no cumplió el esquema JSON ({error}). Responde de nuevo SOLO con JSON válido y "
    "completo; si hace falta, sé más breve en las citas."
)
BASE_DELAY = 4.0  # seconds; doubled on every retry (4, 8, 16, 32, 64)
QUOTA_TZ = ZoneInfo("America/Los_Angeles")  # Gemini daily quotas reset at midnight Pacific time


def next_quota_reset(now: datetime | None = None) -> datetime:
    """Next midnight in Pacific time, when the daily quota starts over."""
    now = (now or datetime.now(QUOTA_TZ)).astimezone(QUOTA_TZ)
    return (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)


REQUEST_TIMEOUT_MS = 90_000  # one hung call must not leave a job on "processing" holding the processing lock


@lru_cache(maxsize=4)
def _shared_client(api_key: str) -> Any:
    """Building a genai client costs ~0.4 s; /ask makes a provider per question, so they share one client."""
    return genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=REQUEST_TIMEOUT_MS))


class RateGate:
    """When the last real call was made. Providers of the same model share one (`gate_for`), so the RPM limit
    holds across questions and across a running job, and two threads never take the same slot."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.last_call: float | None = None


@lru_cache(maxsize=8)
def gate_for(model: str) -> RateGate:
    return RateGate()


class GeminiProvider(LLMProvider):
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        rpm: int,
        cache: DiskCache,
        client: Any = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        jitter: Callable[[], float] = random.random,
        gate: RateGate | None = None,
    ) -> None:
        super().__init__()
        self.model = model
        self.rpm = max(rpm, 1)
        self.cache = cache
        self._client = client or _shared_client(api_key)  # the cache keeps the reference: a client closes on GC
        self._sleep = sleep
        self._clock = clock
        self._jitter = jitter
        self._gate = gate or RateGate()

    @classmethod
    def from_settings(cls, settings: Settings, model: str | None = None) -> GeminiProvider:
        """`model` picks the model of a task (e.g. `settings.gemini_model_label`); default `GEMINI_MODEL`."""
        if not settings.llm_configured or settings.gemini_api_key is None:
            raise LLMError("GEMINI_API_KEY está vacía: configúrala en backend/.env")
        return cls(
            api_key=settings.gemini_api_key.get_secret_value(),
            model=model or settings.gemini_model,
            rpm=settings.gemini_rpm,
            cache=DiskCache(settings.llm_cache_dir),
            gate=gate_for(model or settings.gemini_model),
        )

    # ------------------------------------------------------------------ public

    def generate(self, prompt: str, response_model: type[T]) -> T:
        self.stats.requests += 1
        key = DiskCache.key(self.model, prompt, response_model)
        cached = self.cache.get(key)
        if cached is not None:
            try:
                result = response_model.model_validate_json(cached)
                self.stats.cache_hits += 1
                return result
            except ValidationError:
                self.stats.validation_failures += 1  # corrupt cache entry: ask again

        hint = ""
        for attempt in range(MAX_INVALID_ANSWERS):
            if attempt:
                if self.deadline is not None and self._clock() >= self.deadline:
                    break
                self.stats.retries += 1
            text = self._call(prompt if not hint else f"{prompt}\n\n{hint}", response_model)
            try:
                result = response_model.model_validate_json(text or "")
            except ValidationError as exc:
                self.stats.validation_failures += 1
                # the same prompt at temperature 0 tends to fail the same way: say what was wrong (the answer is
                # still cached under the original prompt)
                hint = RETRY_HINT.format(error=str(exc.errors()[0]["msg"])[:120] if exc.errors() else "JSON inválido")
                continue
            self.cache.set(key, text)
            return result
        raise LLMError(f"El modelo no devolvió una respuesta válida tras {MAX_INVALID_ANSWERS} intentos")

    # ------------------------------------------------------------------ internals

    def _wait_for_slot(self) -> None:
        """Keep at least 60/rpm seconds between two real API calls."""
        interval = 60.0 / self.rpm
        with self._gate.lock:
            if self._gate.last_call is not None:
                wait = self._gate.last_call + interval - self._clock()
                if wait > 0:
                    self._sleep(wait)
            self._gate.last_call = self._clock()

    def _call(self, prompt: str, response_model: type[T]) -> str | None:
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=response_model,
            temperature=0.0,
        )
        for attempt in range(MAX_TRANSIENT_RETRIES + 1):
            self._wait_for_slot()
            self.stats.api_calls += 1
            try:
                response = self._client.models.generate_content(model=self.model, contents=prompt, config=config)
                return response.text
            except errors.APIError as exc:
                code = exc.code or 0
                message = "".join(str(exc.message).lower().split())  # "per day" and "PerDay" are the same limit
                if code == 429 and ("perday" in message or "daily" in message):
                    raise QuotaExhaustedError(next_quota_reset()) from None  # daily limit: retrying is useless
                transient = code == 429 or code >= 500 or code == 0
                if not transient:
                    raise LLMError(f"Gemini rechazó la petición (HTTP {code})") from None
                reason = f"HTTP {code}"
            except httpx.HTTPError as exc:
                reason = type(exc).__name__
            if attempt == MAX_TRANSIENT_RETRIES:
                if reason == "HTTP 429":
                    raise QuotaExhaustedError(next_quota_reset())
                raise LLMError(f"Gemini no respondió tras {MAX_TRANSIENT_RETRIES} reintentos ({reason})")
            delay = BASE_DELAY * 2**attempt + self._jitter()
            if self.deadline is not None and self._clock() + delay > self.deadline:
                raise LLMError("El modelo está tardando demasiado en responder; intenta de nuevo en un momento")
            self.stats.retries += 1
            self._sleep(delay)
        raise LLMError("unreachable")  # pragma: no cover
