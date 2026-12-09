"""LLM layer: label_batch with a fake provider; GeminiProvider with a fake client (no network)."""

import json
from datetime import datetime
from types import SimpleNamespace

import pytest
from google.genai import errors

from app.schemas.labeling import Label, LabelBatchResponse
from app.services.ai.llm.base import LLMError, LLMProvider, QuotaExhaustedError
from app.services.ai.llm.cache import DiskCache
from app.services.ai.llm.checkpoint import JsonlCheckpoint
from app.services.ai.llm.gemini import BASE_DELAY, QUOTA_TZ, GeminiProvider, next_quota_reset
from app.services.ai.llm.labeling import GUIDE, MAX_BATCH, MissingLabelsError, build_prompt, label_batch


class FakeProvider(LLMProvider):
    """Answers with scripted `{prompt-number: label}` maps, one per call."""

    def __init__(self, script: list[dict[int, str]]) -> None:
        super().__init__()
        self.script = script
        self.prompts: list[str] = []

    def generate(self, prompt, response_model):
        self.stats.requests += 1
        self.prompts.append(prompt)
        answer = self.script[len(self.prompts) - 1]
        return response_model.model_validate({"labels": [{"id": i, "label": lab} for i, lab in answer.items()]})


ITEMS = [
    ("s-a", "El alumno deberá inscribirse."),
    ("s-b", "Salvo que exista causa justificada."),
    ("s-c", "Capítulo uno."),
]


def test_label_batch_returns_the_callers_ids_in_order() -> None:
    provider = FakeProvider([{3: "OTHER", 1: "RULE", 2: "EXCEPTION"}])
    got = label_batch(provider, ITEMS)
    assert [(g.id, g.label) for g in got] == [("s-a", Label.RULE), ("s-b", Label.EXCEPTION), ("s-c", Label.OTHER)]


def test_prompt_has_the_full_guide_tie_break_and_sentences_with_short_numbers() -> None:
    provider = FakeProvider([{1: "RULE", 2: "RULE", 3: "RULE"}])
    label_batch(provider, ITEMS)
    prompt = provider.prompts[0]
    for label in ("RULE", "CONDITION", "PROCESS", "EXCEPTION", "OTHER"):
        assert f"| {label} |" in prompt
    assert "EXCEPTION > CONDITION > RULE > PROCESS > OTHER" in prompt
    assert "1. El alumno deberá inscribirse." in prompt and "3. Capítulo uno." in prompt
    assert "s-a" not in prompt  # the model never sees the caller's ids
    assert '"garbled"' in prompt


def test_guide_examples_cover_several_sectors_and_avoid_the_reserved_domain() -> None:
    lowered = GUIDE.lower()
    for sector_word in ("hipotecario", "clínica", "inquilinos", "técnico", "empleado", "seguro", "cliente"):
        assert sector_word in lowered
    for banned in ("logíst", "paquet", "carga", "flete", "carta porte", "sat ", "fiscal", "transporte"):
        assert banned not in lowered


def test_skipped_ids_are_asked_again_only_for_the_missing_ones() -> None:
    provider = FakeProvider([{1: "RULE"}, {1: "EXCEPTION"}, {1: "OTHER"}])  # 2 rounds each skip some
    got = label_batch(provider, ITEMS)
    assert [(g.id, g.label.value) for g in got] == [("s-a", "RULE"), ("s-b", "EXCEPTION"), ("s-c", "OTHER")]
    assert provider.prompts[1].count("\n") < provider.prompts[0].count("\n") + 1
    assert "El alumno deberá inscribirse." not in provider.prompts[1].split("ORACIONES A CLASIFICAR")[1]


def test_unknown_and_repeated_ids_are_ignored() -> None:
    provider = FakeProvider([{1: "RULE", 7: "OTHER", 2: "EXCEPTION", 3: "OTHER"}])
    assert len(label_batch(provider, ITEMS)) == 3


def test_missing_labels_after_all_rounds_raise_with_the_partial_result() -> None:
    provider = FakeProvider([{1: "RULE"}, {}, {}])
    with pytest.raises(MissingLabelsError) as info:
        label_batch(provider, ITEMS)
    assert info.value.missing == ["s-b", "s-c"] and [p.id for p in info.value.partial] == ["s-a"]
    assert provider.stats.requests == 3


def test_batch_limits_and_duplicate_ids_are_rejected() -> None:
    provider = FakeProvider([])
    with pytest.raises(ValueError):
        label_batch(provider, [])
    with pytest.raises(ValueError):
        label_batch(provider, [(f"s{i}", "texto de prueba largo") for i in range(MAX_BATCH + 1)])
    with pytest.raises(ValueError):
        label_batch(provider, [("x", "uno"), ("x", "dos")])


def test_build_prompt_collapses_whitespace() -> None:
    assert "1. a b c" in build_prompt([(1, "a  b\n c")])


# ------------------------------------------------------------------ GeminiProvider with a fake client


class FakeClient:
    """Plays a list of outcomes: a JSON string answers, an exception is raised."""

    def __init__(self, outcomes: list) -> None:
        self.outcomes = list(outcomes)
        self.calls = 0
        self.models = SimpleNamespace(generate_content=self._generate)

    def _generate(self, *, model, contents, config):
        self.calls += 1
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return SimpleNamespace(text=outcome)


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0
        self.slept: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


GOOD = json.dumps({"labels": [{"id": 1, "label": "RULE"}]})


def _provider(tmp_path, outcomes, rpm=10):
    clock = Clock()
    client = FakeClient(outcomes)
    provider = GeminiProvider(
        api_key="unused",
        model="fake-model",
        rpm=rpm,
        cache=DiskCache(tmp_path),
        client=client,
        sleep=clock.sleep,
        clock=lambda: clock.now,
        jitter=lambda: 0.0,
    )
    return provider, client, clock


def test_second_identical_request_is_served_from_disk_cache(tmp_path) -> None:
    provider, client, _ = _provider(tmp_path, [GOOD])
    first = provider.generate("prompt", LabelBatchResponse)
    again = provider.generate("prompt", LabelBatchResponse)
    assert first == again and client.calls == 1
    assert provider.stats.as_dict() == {
        "requests": 2,
        "api_calls": 1,
        "cache_hits": 1,
        "retries": 0,
        "validation_failures": 0,
    }
    fresh, fresh_client, _ = _provider(tmp_path, [])  # a new process reads the same cache
    assert fresh.generate("prompt", LabelBatchResponse) == first and fresh_client.calls == 0


def test_cache_key_depends_on_model_schema_and_prompt() -> None:
    k = DiskCache.key("m", "p", LabelBatchResponse)
    assert k != DiskCache.key("m2", "p", LabelBatchResponse) and k != DiskCache.key("m", "p2", LabelBatchResponse)


def test_429_and_server_errors_are_retried_with_exponential_backoff(tmp_path) -> None:
    outcomes = [errors.ClientError(429, {}), errors.ServerError(503, {}), GOOD]
    provider, client, clock = _provider(tmp_path, outcomes, rpm=600)
    assert provider.generate("p", LabelBatchResponse).labels[0].label == Label.RULE
    assert client.calls == 3 and provider.stats.retries == 2
    assert BASE_DELAY in clock.slept and 2 * BASE_DELAY in clock.slept


def test_a_client_error_that_is_not_429_fails_without_retrying(tmp_path) -> None:
    provider, client, _ = _provider(tmp_path, [errors.ClientError(400, {})])
    with pytest.raises(LLMError):
        provider.generate("p", LabelBatchResponse)
    assert client.calls == 1


def test_gives_up_after_the_transient_retries(tmp_path) -> None:
    provider, client, _ = _provider(tmp_path, [errors.ServerError(500, {})] * 10, rpm=600)
    with pytest.raises(LLMError):
        provider.generate("p", LabelBatchResponse)
    assert client.calls == 6  # first try + 5 retries


def test_invalid_output_is_counted_and_retried_and_never_cached(tmp_path) -> None:
    bad = json.dumps({"labels": [{"id": 1, "label": "NOT_A_CLASS"}]})
    provider, client, _ = _provider(tmp_path, [bad, "no es json", GOOD], rpm=600)
    assert provider.generate("p", LabelBatchResponse).labels[0].label == Label.RULE
    assert provider.stats.validation_failures == 2 and provider.stats.retries == 2 and client.calls == 3


def test_three_invalid_answers_raise_and_nothing_is_cached(tmp_path) -> None:
    provider, _, _ = _provider(tmp_path, ["x", "y", "z"], rpm=600)
    with pytest.raises(LLMError):
        provider.generate("p", LabelBatchResponse)
    assert provider.cache.get(DiskCache.key("fake-model", "p", LabelBatchResponse)) is None


def test_requests_per_minute_limit_spaces_real_calls_but_not_cache_hits(tmp_path) -> None:
    provider, _, clock = _provider(tmp_path, [GOOD, GOOD, GOOD], rpm=10)  # 6 s between calls
    provider.generate("a", LabelBatchResponse)
    provider.generate("b", LabelBatchResponse)
    provider.generate("b", LabelBatchResponse)  # cache hit: no wait
    provider.generate("c", LabelBatchResponse)
    assert clock.slept == [6.0, 6.0]


def test_persistent_429_raises_quota_exhausted_with_the_next_pacific_midnight(tmp_path) -> None:
    provider, client, _ = _provider(tmp_path, [errors.ClientError(429, {})] * 10, rpm=600)
    with pytest.raises(QuotaExhaustedError) as caught:
        provider.generate("p", LabelBatchResponse)
    assert client.calls == 6
    assert caught.value.resets_at > datetime.now(QUOTA_TZ)
    assert (caught.value.resets_at.hour, caught.value.resets_at.minute) == (0, 0)


def test_next_quota_reset_is_midnight_pacific_of_the_following_day() -> None:
    now = datetime(2026, 12, 2, 18, 30, tzinfo=QUOTA_TZ)
    assert next_quota_reset(now) == datetime(2026, 12, 3, 0, 0, tzinfo=QUOTA_TZ)


def test_label_batch_returns_the_garbled_flag() -> None:
    class Garbled(FakeProvider):
        def generate(self, prompt, response_model):
            self.prompts.append(prompt)
            labels = [
                {"id": 1, "label": "RULE"},
                {"id": 2, "label": "OTHER", "garbled": True},
                {"id": 3, "label": "OTHER"},
            ]
            return response_model.model_validate({"labels": labels})

    got = label_batch(Garbled([]), ITEMS)
    assert [g.garbled for g in got] == [False, True, False]


def test_checkpoint_resumes_and_keeps_every_record(tmp_path) -> None:
    ckpt = JsonlCheckpoint(tmp_path / "sub" / "labels.jsonl")
    assert ckpt.load() == {}
    ckpt.append([{"key": "a", "label": "RULE"}, {"key": "b", "label": "OTHER"}])
    ckpt.append([{"key": "c", "label": "PROCESS"}])
    assert list(JsonlCheckpoint(tmp_path / "sub" / "labels.jsonl").load()) == ["a", "b", "c"]


def test_daily_429_stops_at_once_without_retrying(tmp_path) -> None:
    body = {"error": {"message": "Generate content requests per day limit exceeded on Free Tier."}}
    provider, client, _ = _provider(tmp_path, [errors.ClientError(429, body)] * 10, rpm=600)
    with pytest.raises(QuotaExhaustedError):
        provider.generate("p", LabelBatchResponse)
    assert client.calls == 1


def test_daily_quota_is_detected_however_the_message_is_spelled(tmp_path) -> None:
    for text in ("PerDayPerProjectPerModel-FreeTier exceeded", "You exceeded your DAILY quota"):
        provider, client, _ = _provider(tmp_path, [errors.ClientError(429, {"error": {"message": text}})] * 10, rpm=600)
        with pytest.raises(QuotaExhaustedError):
            provider.generate("p" + text, LabelBatchResponse)
        assert client.calls == 1


def test_an_invalid_answer_is_asked_again_with_what_was_wrong(tmp_path) -> None:
    seen: list[str] = []

    class Spy(FakeClient):
        def _generate(self, *, model, contents, config):
            seen.append(contents)
            return super()._generate(model=model, contents=contents, config=config)

    provider, _, _ = _provider(tmp_path, [], rpm=600)
    provider._client = Spy(["{not json", GOOD])
    result = provider.generate("la pregunta", LabelBatchResponse)
    assert result.labels and "AVISO" not in seen[0] and "AVISO" in seen[1] and seen[1].startswith("la pregunta")
    assert provider.stats.validation_failures == 1
    # and it is cached under the original prompt, so the next time nothing is called
    provider._client = Spy([])
    assert provider.generate("la pregunta", LabelBatchResponse).labels and provider.stats.cache_hits == 1


def test_a_deadline_stops_the_retries_of_a_slow_model(tmp_path) -> None:
    provider, client, clock = _provider(
        tmp_path, [errors.ServerError(503, {"error": {"message": "busy"}})] * 10, rpm=600
    )
    provider.deadline = clock.now + 5  # the first wait is 4 s and the second 8 s: it must not take the second
    with pytest.raises(LLMError, match="tardando demasiado"):
        provider.generate("slow", LabelBatchResponse)
    assert client.calls == 2
