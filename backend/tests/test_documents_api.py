"""GET /documents and GET /documents/{id} after processing with the fake pipeline."""

from pipeline_fakes import TEXT

from app.models import Job


def test_list_and_detail_show_stats_and_the_latest_job(env) -> None:
    client, factory, _ = env
    first = client.post("/documents/text", json={"title": "Becas", "text": TEXT}).json()
    second = client.post("/documents/text", json={"title": "Otro", "text": TEXT}).json()
    with factory() as s:
        s.add(Job(id="later", document_id=first["document_id"], status="pending"))
        s.commit()

    listed = client.get("/documents").json()
    assert [d["title"] for d in listed] == ["Otro", "Becas"]  # newest first
    by_id = {d["id"]: d for d in listed}
    assert by_id[first["document_id"]]["job_status"] == "pending"  # the latest job wins
    assert by_id[second["document_id"]]["job_status"] == "done"
    assert listed[0]["created_at"].endswith("Z") and listed[0]["source_type"] == "text"

    detail = client.get(f"/documents/{second['document_id']}").json()
    assert detail["stats"]["nodes"] == 4 and detail["stats"]["relations"] == 1
    assert detail["stats"]["relations_dropped_bad_quote"] == 0 and detail["stats"]["filtered_pct"] == 0.0
    assert {"sentences", "chunks", "filtered_pct", "nodes", "relations", "relations_dropped_bad_quote",
            "noise", "filter", "knowledge"} == set(detail["stats"])  # fmt: skip
    assert detail["stats"]["knowledge"]["llm"] is not None
    # the list carries what the cards need: the latest job (to reopen its progress) and the counts
    assert by_id[second["document_id"]]["job_id"] and by_id[second["document_id"]]["nodes"] == 4
    assert by_id[first["document_id"]]["job_id"] == "later" and by_id[first["document_id"]]["job_error"] is None
    assert client.get("/documents/nope").status_code == 404
