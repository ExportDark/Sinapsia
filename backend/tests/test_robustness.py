"""Robustness of the backend: SQLite under a long job, the shared RPM limit, the cache under concurrency."""

import json
import threading

from sqlalchemy import inspect, text
from test_llm import GOOD, Clock, FakeClient

from app.core.config import Settings
from app.core.database import BUSY_TIMEOUT_SECONDS, create_db_engine, init_db
from app.schemas.labeling import LabelBatchResponse
from app.services.ai.llm.cache import DiskCache
from app.services.ai.llm.gemini import GeminiProvider, RateGate, gate_for


def test_sqlite_uses_wal_and_waits_for_a_busy_database(tmp_path) -> None:
    engine = create_db_engine(f"sqlite:///{tmp_path / 'wal.db'}")
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert connection.execute(text("PRAGMA busy_timeout")).scalar() == BUSY_TIMEOUT_SECONDS * 1000
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_init_db_adds_an_index_that_an_older_database_lacks(tmp_path) -> None:
    engine = create_db_engine(f"sqlite:///{tmp_path / 'old.db'}")
    init_db(engine)
    with engine.begin() as connection:
        connection.execute(text("DROP INDEX ix_jobs_document"))
        connection.execute(text("DROP INDEX ix_evidences_chunk"))
    init_db(engine)
    names = {i["name"] for t in ("jobs", "evidences") for i in inspect(engine).get_indexes(t)}
    assert {"ix_jobs_document", "ix_evidences_chunk"} <= names


def _provider(tmp_path, clock: Clock, gate: RateGate | None, name: str) -> GeminiProvider:
    return GeminiProvider(
        api_key="unused", model="fake-model", rpm=10, cache=DiskCache(tmp_path / name), client=FakeClient([GOOD]),
        sleep=clock.sleep, clock=lambda: clock.now, jitter=lambda: 0.0, gate=gate,
    )  # fmt: skip


def test_providers_sharing_a_gate_share_the_requests_per_minute_limit(tmp_path) -> None:
    clock, gate = Clock(), RateGate()
    a, b = _provider(tmp_path, clock, gate, "a"), _provider(tmp_path, clock, gate, "b")  # like two /ask questions
    a.generate("one", LabelBatchResponse)
    b.generate("two", LabelBatchResponse)
    assert clock.slept == [6.0]  # the second real call waited for the first one's slot


def test_providers_without_a_shared_gate_do_not_wait_for_each_other(tmp_path) -> None:
    clock = Clock()
    a, b = _provider(tmp_path, clock, None, "a"), _provider(tmp_path, clock, None, "b")
    a.generate("one", LabelBatchResponse)
    b.generate("two", LabelBatchResponse)
    assert clock.slept == []


def test_from_settings_uses_one_gate_per_model() -> None:
    assert gate_for("m1") is gate_for("m1") and gate_for("m1") is not gate_for("m2")
    settings = Settings(_env_file=None, gemini_api_key="k")
    assert GeminiProvider.from_settings(settings)._gate is GeminiProvider.from_settings(settings)._gate


def test_two_writers_of_the_same_cache_key_do_not_collide(tmp_path) -> None:
    cache = DiskCache(tmp_path)
    key = DiskCache.key("m", "p", LabelBatchResponse)
    payload = json.dumps({"labels": []})
    errors: list[Exception] = []

    def write() -> None:
        try:
            for _ in range(50):
                cache.set(key, payload)
                assert cache.get(key) in (None, payload)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=write) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert errors == [] and cache.get(key) == payload
    assert not list(tmp_path.rglob("*.tmp"))  # no temporary file left behind


def test_an_unwritable_cache_costs_nothing_but_the_cache(tmp_path) -> None:
    blocker = tmp_path / "not-a-folder"
    blocker.write_text("x")
    cache = DiskCache(blocker)  # its folder cannot be created
    cache.set("ab" + "0" * 62, "{}")
    assert cache.get("ab" + "0" * 62) is None


def test_a_job_whose_row_was_deleted_is_skipped(env) -> None:
    from app.services.pipeline import Source, run_job

    _, factory, pipeline = env
    run_job(factory, "no-such-job", Source(text="Hola."), pipeline)  # must not raise


def test_latest_job_of_each_document_comes_from_one_query(env) -> None:
    from datetime import UTC, datetime, timedelta

    from app.api.documents import _latest_job_rows
    from app.models import Document, Job

    _, factory, _ = env
    now = datetime.now(UTC).replace(tzinfo=None)
    with factory() as session:
        for doc in ("a", "b"):
            session.add(Document(id=doc, title=doc, source_type="text", page_count=0))
        session.add_all(
            [
                Job(id="a1", document_id="a", status="error", progress=10, created_at=now - timedelta(minutes=5)),
                Job(id="a2", document_id="a", status="done", progress=100, created_at=now),
                Job(id="b1", document_id="b", status="processing", progress=50, created_at=now),
            ]
        )
        session.commit()
        assert {d: j.id for d, j in _latest_job_rows(session).items()} == {"a": "a2", "b": "b1"}
        assert list(_latest_job_rows(session, "a")) == ["a"]
