"""Real Gemini call. Skipped by default (pytest.ini); run with: pytest -m integration."""

import pytest

from app.core.config import get_settings
from app.schemas.labeling import Label
from app.services.ai.llm.gemini import GeminiProvider
from app.services.ai.llm.labeling import label_batch

pytestmark = pytest.mark.integration


def test_label_batch_against_the_real_api() -> None:
    settings = get_settings()
    if not settings.llm_configured:
        pytest.skip("GEMINI_API_KEY is empty in backend/.env")
    provider = GeminiProvider.from_settings(settings)
    got = label_batch(provider, [("a", "El empleado deberá reportar cualquier incidente dentro de 24 horas.")])
    assert got[0].id == "a" and got[0].label == Label.RULE
