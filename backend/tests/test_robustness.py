"""Robustness of the backend: SQLite under a long job, the shared RPM limit, the cache under concurrency."""

import json
import threading

from fastapi.testclient import TestClient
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


def test_lone_surrogates_are_a_422_not_a_500(env) -> None:
    client, _, _ = env
    body = '{"text": "Hola \\ud800 mundo", "title": "t"}'
    r = client.post("/documents/text", content=body, headers={"content-type": "application/json"})
    assert r.status_code == 422
    r = client.post(
        "/documents/text", content='{"text": "ok", "title": "\\udfff"}', headers={"content-type": "application/json"}
    )
    assert r.status_code == 422
    r = client.post("/ask", content='{"question": "\\ud800?"}', headers={"content-type": "application/json"})
    assert r.status_code == 422


def test_a_document_without_stats_still_has_a_detail(env) -> None:
    from app.models import Document

    client, factory, _ = env
    with factory() as session:
        session.add(Document(id="00000000-0000-0000-0000-000000000001", title="x", source_type="text", page_count=0))
        session.flush()
        session.execute(text("UPDATE documents SET stats = 'null'"))
        session.commit()
    assert client.get("/documents/00000000-0000-0000-0000-000000000001").status_code == 200


def test_a_review_with_too_many_ids_is_a_422(env) -> None:
    client, _, _ = env
    doc = client.post("/documents/text", json={"text": "El comité revisa."}).json()["document_id"]
    r = client.post(
        f"/documents/{doc}/relations/review", json={"status": "ACCEPTED", "relation_ids": [str(i) for i in range(1001)]}
    )
    assert r.status_code == 422


def test_the_api_token_is_required_only_when_configured(env) -> None:
    from app.main import app

    client, _, _ = env
    assert client.get("/documents").status_code == 200  # no token configured: open
    import app.core.limits as limits

    original = limits.get_settings
    limits.get_settings = lambda: Settings(_env_file=None, api_token="secret")
    try:
        guarded = TestClient(app)
        assert guarded.get("/documents").status_code == 401
        assert guarded.get("/documents", headers={"X-Api-Token": "wrong"}).status_code == 401
        assert guarded.get("/documents", headers={"X-Api-Token": "secret"}).status_code == 200
        assert guarded.get("/health").status_code == 200  # the app finds the server before it knows the token
    finally:
        limits.get_settings = original


def test_a_chunked_body_over_the_limit_is_cut_with_413(env) -> None:
    client, _, _ = env

    def chunks():  # no Content-Length: only counting the bytes can stop it
        for _ in range(80):  # 8 MB, over the 7 MB the text route can have
            yield b"x" * (100 * 1024)

    r = client.post("/documents/text", content=chunks(), headers={"content-type": "application/json"})
    assert r.status_code == 413
    r = client.post("/ask", content=b"x" * (2 * 1024 * 1024), headers={"content-type": "application/json"})
    assert r.status_code == 413  # small routes have a small limit


def test_the_job_queue_runs_in_order_and_survives_a_failing_job() -> None:
    from app.services.pipeline import JobQueue

    done: list[int] = []
    finished = threading.Event()
    jobs = JobQueue()

    def boom() -> None:
        raise RuntimeError("one bad job")

    jobs.submit(done.append, 1)
    jobs.submit(boom)
    jobs.submit(done.append, 2)
    jobs.submit(done.append, 3)
    jobs.submit(finished.set)
    assert finished.wait(5) and done == [1, 2, 3]
    jobs.stop()


def test_only_one_active_job_per_document(env) -> None:
    import pytest
    from sqlalchemy.exc import IntegrityError

    from app.models import Document, Job

    _, factory, _ = env
    with factory() as session:
        session.add(Document(id="d", title="t", source_type="text", page_count=0))
        session.add(Job(id="old", document_id="d", status="error"))
        session.add(Job(id="a", document_id="d", status="pending"))
        session.commit()
        session.add(Job(id="b", document_id="d", status="processing"))
        with pytest.raises(IntegrityError):
            session.commit()


def test_deleting_a_document_survives_a_chroma_failure(env) -> None:
    client, factory, pipeline = env
    doc_id = client.post("/documents/text", json={"text": "El comité revisa."}).json()["document_id"]

    def broken(*_):
        raise RuntimeError("chroma is down")

    pipeline.store.delete_document_chunks = broken
    assert client.delete(f"/documents/{doc_id}").status_code == 204
    assert client.get(f"/documents/{doc_id}").status_code == 404
