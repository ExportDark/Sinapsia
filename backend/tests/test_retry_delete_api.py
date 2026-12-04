"""POST /documents/{id}/retry and DELETE /documents/{id} (DECISIONS §15.10). Fakes, no network."""

from pipeline_fakes import TEXT, BrokenProvider, FakePipeline

from app.api.documents import get_pipeline
from app.main import app
from app.models import Job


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
