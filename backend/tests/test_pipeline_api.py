"""POST /documents, POST /documents/text and GET /jobs/{id} running the whole pipeline with fakes: no e5, no
Chroma files, no network. Background tasks run inside the TestClient call."""

import pymupdf
from pipeline_fakes import TEXT, BrokenProvider, FakePipeline
from sqlalchemy import select

from app.api.documents import MAX_PDF_BYTES, MAX_TEXT_BYTES, get_pipeline
from app.main import app
from app.models import Document, Evidence, Job, Node, Relation, Sentence
from app.services.pipeline import Source, run_job


def test_pasted_text_is_processed_end_to_end(env) -> None:
    client, factory, pipeline = env
    response = client.post("/documents/text", json={"title": "Becas", "text": TEXT})
    assert response.status_code == 202
    body = response.json()
    job = client.get(f"/jobs/{body['job_id']}").json()
    assert job == {"id": body["job_id"], "document_id": body["document_id"], "status": "done",
                   "stage": "saving", "progress": 100, "error": None}  # fmt: skip
    with factory() as s:
        doc = s.get(Document, body["document_id"])
        assert doc.title == "Becas" and doc.source_type == "text"
        assert doc.stats["nodes"] == 4 and doc.stats["relations"] == 1
        assert doc.stats["relations_dropped_bad_quote"] == 0 and doc.stats["knowledge"]["chunks_sent"] >= 1
        types = sorted(n.type for n in s.scalars(select(Node)))
        assert types == ["CONDITION", "ENTITY", "PROCESS", "RULE"]
        relation = s.scalars(select(Relation)).one()
        assert (relation.type, relation.status) == ("INVOLVES", "PROPOSED")
        assert s.scalars(select(Sentence).where(Sentence.predicted_label == "RULE")).first() is not None
    assert len(pipeline.store.nodes) == 4 and pipeline.store.chunks


def test_processing_the_same_document_again_does_not_duplicate_the_graph(env) -> None:
    client, factory, pipeline = env
    doc_id = client.post("/documents/text", json={"text": TEXT}).json()["document_id"]
    with factory() as s:
        s.add(Job(id="again", document_id=doc_id))
        s.commit()
    run_job(factory, "again", Source(title="Texto pegado", text=TEXT), pipeline)
    with factory() as s:
        assert s.get(Job, "again").status == "done"
        assert len(s.scalars(select(Node)).all()) == 4 and len(s.scalars(select(Relation)).all()) == 1
        assert len(s.scalars(select(Evidence).where(Evidence.relation_id.is_not(None))).all()) == 1
    assert len(pipeline.store.nodes) == 4


def test_llm_errors_end_the_job_with_a_readable_message(env) -> None:
    client, factory, _ = env
    app.dependency_overrides[get_pipeline] = lambda: FakePipeline(BrokenProvider())
    job_id = client.post("/documents/text", json={"text": TEXT}).json()["job_id"]
    job = client.get(f"/jobs/{job_id}").json()
    assert job["status"] == "error" and "GEMINI_API_KEY" in job["error"]
    assert job["stage"] == "extracting_knowledge"


def test_a_pdf_upload_is_saved_and_processed(env, tmp_path) -> None:
    client, factory, _ = env
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "El solicitante deberá entregar la solicitud firmada.", fontsize=11)
    data = pdf.tobytes()
    response = client.post("/documents", files={"file": ("becas.pdf", data, "application/pdf")})
    assert response.status_code == 202
    body = response.json()
    assert client.get(f"/jobs/{body['job_id']}").json()["status"] == "done"
    assert (tmp_path / "uploads" / f"{body['document_id']}.pdf").read_bytes() == data
    with factory() as s:
        doc = s.get(Document, body["document_id"])
        assert (doc.title, doc.filename, doc.page_count) == ("becas", "becas.pdf", 1)


def test_input_errors(env) -> None:
    client, _, _ = env
    assert client.post("/documents", files={"file": ("a.pdf", b"hola", "application/pdf")}).status_code == 422
    big = b"%PDF" + b"0" * MAX_PDF_BYTES
    assert client.post("/documents", files={"file": ("a.pdf", big, "application/pdf")}).status_code == 413
    assert client.post("/documents/text", json={"text": "   "}).status_code == 422
    assert client.post("/documents/text", json={"text": ""}).status_code == 422
    too_long = "ñ" * (MAX_TEXT_BYTES // 2 + 1)  # under the limit in characters, over it in UTF-8 bytes
    assert client.post("/documents/text", json={"text": too_long}).status_code == 413
    long_title = "t" * 301
    assert client.post("/documents/text", json={"title": long_title, "text": "Hola."}).status_code == 422
    pdf = ("a.pdf", b"%PDF-1.4", "application/pdf")
    assert client.post("/documents", files={"file": pdf}, data={"title": long_title}).status_code == 422
    assert client.get("/jobs/nope").status_code == 404


def test_the_day4_report_summarizes_the_document(env) -> None:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    from day4_e2e import report

    client, factory, _ = env
    body = client.post("/documents/text", json={"title": "Becas", "text": TEXT}).json()
    with factory() as s:
        text = report(s, s.get(Document, body["document_id"]), s.get(Job, body["job_id"]), "becas")
    assert "Job: `done`" in text and "| RULE | 1 |" in text and "| INVOLVES | 1 |" in text
    assert "descartadas por cita inexistente: 0 (0.0 %)" in text
    assert "—INVOLVES→ **Comité** (ENTITY)" in text and "Evidencia: p. 1: «El comité revisa»" in text


def test_a_retry_keeps_the_human_reviews_of_relations_that_come_back(env) -> None:
    client, factory, pipeline = env
    doc_id = client.post("/documents/text", json={"text": TEXT}).json()["document_id"]
    with factory() as s:
        relation = s.scalars(select(Relation)).one()
        old_id = relation.id
    assert client.patch(f"/relations/{old_id}", json={"status": "ACCEPTED"}).status_code == 200

    again = client.post(f"/documents/{doc_id}/retry").json()
    assert client.get(f"/jobs/{again['job_id']}").json()["status"] == "done"
    with factory() as s:
        relation = s.scalars(select(Relation)).one()
        assert relation.status == "ACCEPTED"  # the new run made the same relation: the decision survives
        assert s.get(Document, doc_id).stats["knowledge"]["reviews_kept"] == 1


def test_reviews_of_relations_that_do_not_come_back_are_counted_as_lost(env) -> None:
    from app.services.pipeline import reapply_reviews

    client, factory, _ = env
    doc_id = client.post("/documents/text", json={"text": TEXT}).json()["document_id"]
    with factory() as s:
        kept = reapply_reviews(s, doc_id, {("otro", "RULE", "tema", "ENTITY", "INVOLVES"): "REJECTED"})
        assert kept == {"reviews_kept": 0, "reviews_lost": 1}
        assert s.scalars(select(Relation)).one().status == "PROPOSED"


def test_reviews_survive_a_retry_that_fails_halfway(env) -> None:
    client, factory, pipeline = env
    doc_id = client.post("/documents/text", json={"text": TEXT}).json()["document_id"]
    with factory() as s:
        relation_id = s.scalars(select(Relation)).one().id
    client.patch(f"/relations/{relation_id}", json={"status": "ACCEPTED"})

    app.dependency_overrides[get_pipeline] = lambda: FakePipeline(BrokenProvider())  # the retry fails after the reset
    failed = client.post(f"/documents/{doc_id}/retry").json()
    assert client.get(f"/jobs/{failed['job_id']}").json()["status"] == "error"
    with factory() as s:
        assert not s.scalars(select(Relation)).all()  # the graph was dropped...
        assert len(s.get(Document, doc_id).stats["pending_reviews"]) == 1  # ...but the decision was kept

    app.dependency_overrides[get_pipeline] = lambda: pipeline  # and the next one brings it back
    again = client.post(f"/documents/{doc_id}/retry").json()
    assert client.get(f"/jobs/{again['job_id']}").json()["status"] == "done"
    with factory() as s:
        assert s.scalars(select(Relation)).one().status == "ACCEPTED"
        assert "pending_reviews" not in s.get(Document, doc_id).stats
