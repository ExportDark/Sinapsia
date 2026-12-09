"""extract_chunk with a fake provider: prompt, batching, retries of skipped fragments. No network."""

import re
from datetime import datetime

import pytest

from app.schemas.extraction import ExtractionResponse, NodeType, RelationType
from app.services.ai.llm.base import LLMError, LLMProvider, QuotaExhaustedError
from app.services.ai.llm.extraction import (
    GUIDE,
    ChunkInput,
    build_prompt,
    extract_batch,
    extract_chunks,
    make_batches,
)


def _fragment(number: int) -> dict:
    return {
        "fragment": number,
        "elements": [
            {"id": "E1", "type": "RULE", "name": f"Regla {number}", "quote": "deberá inscribirse",
             "attributes": [{"key": "plazo", "value": "10 días"}]},
            {"id": "E2", "type": "ENTITY", "name": "Alumno", "quote": "El alumno"},
        ],
        "relations": [{"source": "E1", "target": "E2", "type": "INVOLVES", "confidence": 0.9, "quote": "El alumno"}],
    }  # fmt: skip


class FakeProvider(LLMProvider):
    """Answers each call with the fragment numbers of `answers[call]`; None means every fragment in the prompt."""

    def __init__(self, answers: list[list[int] | None] | None = None) -> None:
        super().__init__()
        self.answers = answers or []
        self.prompts: list[str] = []

    def generate(self, prompt, response_model):
        assert response_model is ExtractionResponse
        self.prompts.append(prompt)
        call = len(self.prompts) - 1
        numbers = self.answers[call] if call < len(self.answers) else None
        if numbers is None:
            numbers = [int(n) for n in re.findall(r"### FRAGMENTO (\d+)", prompt)]
        return response_model.model_validate({"fragments": [_fragment(n) for n in numbers]})


def _chunk(key: str, size: int = 100) -> ChunkInput:
    return ChunkInput(key=key, sentences=[("RULE", "x" * (size // 2)), ("OTHER", "y" * (size - size // 2))])


def test_prompt_sends_whole_chunks_with_numbered_sentences_and_class_hints() -> None:
    chunk = ChunkInput(
        key="c-1",
        sentences=[("RULE", "El alumno  deberá\ninscribirse."), ("OTHER", "El monto es de $500.")],
        section_title="Capítulo 2 /  Inscripción",
    )
    prompt = build_prompt([(1, chunk)])
    assert prompt.startswith(GUIDE)
    assert "### FRAGMENTO 1 (sección: Capítulo 2 / Inscripción)" in prompt
    assert "[RULE] 1. El alumno deberá inscribirse." in prompt
    assert "[OTHER] 2. El monto es de $500." in prompt  # OTHER sentences still go: context (DECISIONS §15.1)
    assert "c-1" not in prompt  # the model sees short numbers, never the chunk ids


def test_guide_lists_the_ontology_and_avoids_the_reserved_domain() -> None:
    for name in [*NodeType.__members__, *RelationType.__members__]:
        assert name in GUIDE
    lowered = GUIDE.lower()
    for banned in ("transport", "paquete", "carga", "fiscal", "sat ", "impuesto", "logíst"):
        assert banned not in lowered


def test_batches_respect_the_character_and_fragment_budgets() -> None:
    chunks = [_chunk(f"c{i}", 400) for i in range(7)]
    assert [len(b) for b in make_batches(chunks, max_chars=1000, max_fragments=6)] == [2, 2, 2, 1]
    assert [len(b) for b in make_batches(chunks, max_chars=10_000, max_fragments=3)] == [3, 3, 1]
    assert [len(b) for b in make_batches([_chunk("big", 5000)], max_chars=1000)] == [1]  # never dropped


def test_answers_are_mapped_back_to_the_callers_chunk_ids() -> None:
    provider = FakeProvider()
    result = extract_chunks(provider, [_chunk("a"), _chunk("b"), _chunk("c")])
    assert set(result.by_chunk) == {"a", "b", "c"} and result.missing == [] and result.requests == 1
    assert result.by_chunk["b"].elements[0].name == "Regla 2"
    assert result.by_chunk["a"].elements[0].attributes[0].value == "10 días"


def test_skipped_fragments_are_asked_again_alone() -> None:
    provider = FakeProvider([[1, 3]])
    result = extract_batch(provider, [_chunk("a"), _chunk("b"), _chunk("c")])
    assert set(result.by_chunk) == {"a", "b", "c"} and result.requests == 2
    assert provider.prompts[1].count("### FRAGMENTO") == 1  # only "b", renumbered as 1


def test_fragments_still_missing_are_reported_not_raised() -> None:
    provider = FakeProvider([[2, 99], []])  # unknown numbers are ignored
    result = extract_batch(provider, [_chunk("a"), _chunk("b")])
    assert set(result.by_chunk) == {"b"} and result.missing == ["a"]


def test_duplicate_chunk_keys_are_rejected() -> None:
    with pytest.raises(ValueError):
        extract_batch(FakeProvider(), [_chunk("a"), _chunk("a")])


class FailingFirstProvider(FakeProvider):
    """Raises LLMError for any prompt with more than `limit` fragments (like an answer cut off at the output limit)."""

    def __init__(self, limit: int) -> None:
        super().__init__()
        self.limit = limit

    def generate(self, prompt, response_model):
        if prompt.count("### FRAGMENTO") > self.limit:
            self.prompts.append(prompt)
            raise LLMError("respuesta inválida")
        return super().generate(prompt, response_model)


def test_a_batch_the_model_cannot_answer_is_asked_again_in_halves() -> None:
    provider = FailingFirstProvider(limit=2)
    result = extract_batch(provider, [_chunk(k) for k in "abcd"])
    assert set(result.by_chunk) == {"a", "b", "c", "d"} and result.missing == []
    assert result.splits == 1 and result.error is not None


def test_one_fragment_that_never_validates_is_missing_but_the_rest_survive() -> None:
    provider = FailingFirstProvider(limit=0)  # nothing can be answered
    result = extract_batch(provider, [_chunk("a"), _chunk("b")])
    assert result.by_chunk == {} and sorted(result.missing) == ["a", "b"] and result.splits >= 1


def test_quota_errors_are_never_split() -> None:
    class Spent(FakeProvider):
        def generate(self, prompt, response_model):
            raise QuotaExhaustedError(datetime.now())

    with pytest.raises(QuotaExhaustedError):
        extract_batch(Spent(), [_chunk("a"), _chunk("b")])


def test_unknown_fragment_numbers_are_counted() -> None:
    result = extract_batch(FakeProvider([[2, 99], []]), [_chunk("a"), _chunk("b")])
    assert result.unknown_fragments == 1
