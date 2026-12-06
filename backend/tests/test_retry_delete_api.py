"""POST /documents/{id}/retry and DELETE /documents/{id} (DECISIONS §15.10). Fakes, no network."""

from pipeline_fakes import TEXT, BrokenProvider, FakePipeline

from app.api.documents import get_pipeline
from app.main import app
from app.models import Job
from app.services.pipeline import PROCESSING_LOCK


def test_a_failed_document_is_retried_from_its_saved_text(env, tmp_path) -> None:
    client, _, pipeline = env
    app.dependency_overrides[get_pipeline] = lambda: FakePipeline(BrokenProvider())  # e.g. no API key
    first = client.post("/documents/text", json={"title": "Becas", "text": TEXT}).json()
    assert client.get(f"/jobs/{first['job_id']}").json()["status"] == "error"
    assert (tmp_path / "uploads" / f"{first['document_id']}.txt").read_text(encoding="utf-8") == TEXT

    app.dependency_overrides[get_pipeline] = lambda: pipeline  # the key is configured now
    response = client.post(f"/documents/{first['document_id']}/retry")
    assert response.status_code == 202
    again = response.json()
    assert again["document_id"] == first["document_id"] and again["job_id"] != first["job_id"]
    assert client.get(f"/jobs/{again['job_id']}").json()["status"] == "done"
    detail = client.get(f"/documents/{first['document_id']}").json()
    assert detail["job_status"] == "done" and detail["stats"]["nodes"] == 4
    assert len(client.get("/documents").json()) == 1  # the same document, not a new one


def test_retry_errors(env, tmp_path) -> None:
    client, factory, _ = env
    assert client.post("/documents/nope/retry").status_code == 404
    doc_id = client.post("/documents/text", json={"text": TEXT}).json()["document_id"]
    with factory() as s:
        s.add(Job(id="running", document_id=doc_id, status="processing"))
        s.commit()
    response = client.post(f"/documents/{doc_id}/retry")
    assert response.status_code == 409 and "procesando" in response.json()["detail"]
    with factory() as s:
        s.get(Job, "running").status = "error"
        s.commit()
    (tmp_path / "uploads" / f"{doc_id}.txt").unlink()  # e.g. uploaded before the text was kept
    response = client.post(f"/documents/{doc_id}/retry")
    assert response.status_code == 409 and "vuelve a subirlo" in response.json()["detail"]


def test_deleting_a_document_keeps_what_other_documents_support(env, tmp_path) -> None:
    client, factory, pipeline = env
    a = client.post("/documents/text", json={"title": "A", "text": TEXT}).json()["document_id"]
    b = client.post("/documents/text", json={"title": "B", "text": TEXT}).json()["document_id"]  # same nodes, fused
    graph = client.get("/graph").json()["elements"]
    assert len(graph["nodes"]) == 4 and len(graph["edges"]) == 1

    assert client.delete(f"/documents/{a}").status_code == 204
    assert client.get(f"/documents/{a}").status_code == 404
    assert [d["id"] for d in client.get("/documents").json()] == [b]
    graph = client.get("/graph").json()["elements"]
    assert len(graph["nodes"]) == 4 and len(graph["edges"]) == 1  # B still supports all of them
    assert all(n["data"]["document_ids"] == [b] for n in graph["nodes"])
    assert all(m["document_id"] == b for m in pipeline.store.chunks.values())
    assert not (tmp_path / "uploads" / f"{a}.txt").exists()
    with factory() as s:
        assert s.query(Job).filter_by(document_id=a).count() == 0

    assert client.delete(f"/documents/{b}").status_code == 204
    assert client.get("/graph").json()["elements"] == {"nodes": [], "edges": []}
    assert pipeline.store.chunks == {} and pipeline.store.nodes == {}


def test_delete_errors(env) -> None:
    client, factory, _ = env
    assert client.delete("/documents/nope").status_code == 404
    doc_id = client.post("/documents/text", json={"text": TEXT}).json()["document_id"]
    with factory() as s:
        s.add(Job(id="queued", document_id=doc_id, status="pending"))
        s.commit()
    assert client.delete(f"/documents/{doc_id}").status_code == 409
    with factory() as s:
        s.get(Job, "queued").status = "error"
        s.commit()
    with PROCESSING_LOCK:  # another document is being processed
        response = client.delete(f"/documents/{doc_id}")
    assert response.status_code == 409 and "inténtalo cuando termine" in response.json()["detail"]
    assert client.delete(f"/documents/{doc_id}").status_code == 204
