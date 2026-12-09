"""GET /nodes?q=, the filters of /graph, the bulk review of a document and the corpus PDFs as a retry source."""

from pipeline_fakes import TEXT

from app.api.documents import corpus_pdf, stored_source
from app.core.config import Settings
from app.models import Document

OTHER_TEXT = """Reglamento de la biblioteca

El usuario deberá devolver los libros en un plazo de siete días naturales.
"""


def _process(client, text: str, title: str) -> str:
    return client.post("/documents/text", json={"title": title, "text": text}).json()["document_id"]


def test_node_search_ignores_case_and_accents_and_can_be_narrowed(env) -> None:
    client, _, _ = env
    becas = _process(client, TEXT, "Becas")
    biblio = _process(client, OTHER_TEXT, "Biblioteca")

    found = client.get("/nodes", params={"q": "COMITE"}).json()
    assert found[0]["name"] == "Comité" and found[0]["document_ids"] == [becas]  # the name that starts with it first
    assert len(found) > 1 and all("comit" in n["name"].lower() for n in found)
    assert set(found[0]) == {"id", "type", "name", "description", "document_ids"}
    assert client.get("/nodes", params={"q": "comit", "type": "ENTITY"}).json()[0]["type"] == "ENTITY"
    assert client.get("/nodes", params={"q": "comit", "type": "RULE"}).json() == []
    assert client.get("/nodes", params={"q": "comit", "document_id": biblio}).json() == []
    assert client.get("/nodes", params={"q": "comit", "document_id": becas}).json()[0]["name"] == "Comité"
    assert client.get("/nodes", params={"q": "zzzz"}).json() == []


def test_node_search_ranks_names_that_start_with_the_text_first(env) -> None:
    client, _, _ = env
    _process(client, TEXT, "Becas")
    names = [n["name"] for n in client.get("/nodes", params={"q": "co", "limit": 100}).json()]
    assert names == sorted(names, key=lambda n: (not n.lower().startswith("co"), n))  # starts-with before contains
    assert len(client.get("/nodes", params={"q": "co", "limit": 1}).json()) == 1


def test_node_search_errors(env) -> None:
    client, _, _ = env
    assert client.get("/nodes", params={"q": "a"}).status_code == 422
    assert client.get("/nodes").status_code == 422
    assert client.get("/nodes", params={"q": "ab", "type": "NOPE"}).status_code == 422
    assert client.get("/nodes", params={"q": "ab", "limit": 0}).status_code == 422
    assert client.get("/nodes", params={"q": "ab", "document_id": "nope"}).status_code == 404


def test_graph_filters_apply_to_the_relations_only(env) -> None:
    client, _, _ = env
    _process(client, TEXT, "Becas")
    whole = client.get("/graph").json()["elements"]
    edge = whole["edges"][0]["data"]

    accepted = client.get("/graph", params={"status": "ACCEPTED"}).json()["elements"]
    assert accepted["edges"] == [] and len(accepted["nodes"]) == len(whole["nodes"])  # nodes are never filtered
    assert (
        len(client.get("/graph", params=[("status", "ACCEPTED"), ("status", "PROPOSED")]).json()["elements"]["edges"])
        == 1
    )
    assert len(client.get("/graph", params={"min_confidence": edge["confidence"]}).json()["elements"]["edges"]) == 1
    if edge["confidence"] < 1:
        assert (
            client.get("/graph", params={"min_confidence": min(edge["confidence"] + 0.01, 1)}).json()["elements"][
                "edges"
            ]
            == []
        )
    assert client.get("/graph", params={"min_confidence": 1.5}).status_code == 422
    assert client.get("/graph", params={"status": "MAYBE"}).status_code == 422


def test_bulk_review_of_a_document(env) -> None:
    client, _, _ = env
    becas = _process(client, TEXT, "Becas")
    biblio = _process(client, OTHER_TEXT, "Biblioteca")
    rel_id = client.get("/graph").json()["elements"]["edges"][0]["data"]["id"]
    url = f"/documents/{becas}/relations/review"

    assert client.post(f"/documents/{biblio}/relations/review", json={"status": "ACCEPTED"}).json() == {"updated": 0}
    assert client.post(url, json={"status": "ACCEPTED", "relation_ids": ["other"]}).json() == {"updated": 0}
    assert client.post(url, json={"status": "ACCEPTED", "min_confidence": 1.0}).json()["updated"] in (0, 1)
    client.post(url, json={"status": "PROPOSED", "from_status": "ACCEPTED"})  # undo whatever the line above did
    assert client.post(url, json={"status": "ACCEPTED"}).json() == {"updated": 1}
    assert client.get(f"/relations/{rel_id}").json()["status"] == "ACCEPTED"
    assert client.post(url, json={"status": "ACCEPTED"}).json() == {"updated": 0}  # nothing left in PROPOSED
    assert client.post(url, json={"status": "REJECTED", "from_status": "ACCEPTED"}).json() == {"updated": 1}
    assert client.post(url, json={"status": "PROPOSED", "from_status": "PROPOSED"}).json() == {"updated": 0}
    assert client.get(f"/relations/{rel_id}").json()["status"] == "REJECTED"


def test_bulk_review_errors(env) -> None:
    client, _, _ = env
    becas = _process(client, TEXT, "Becas")
    assert client.post("/documents/nope/relations/review", json={"status": "ACCEPTED"}).status_code == 404
    assert client.post(f"/documents/{becas}/relations/review", json={"status": "MAYBE"}).status_code == 422
    assert (
        client.post(
            f"/documents/{becas}/relations/review", json={"status": "ACCEPTED", "min_confidence": 2}
        ).status_code
        == 422
    )
    assert client.post(f"/documents/{becas}/relations/review", json={}).status_code == 422


def test_a_corpus_document_is_processed_from_the_raw_folder(tmp_path) -> None:
    raw = tmp_path / "raw"
    (raw / "train" / "academic").mkdir(parents=True)
    (raw / "train" / "academic" / "tecnm_cap05.pdf").write_bytes(b"%PDF-1.4")
    settings = Settings(_env_file=None, raw_dir=raw, uploads_dir=tmp_path / "uploads")
    corpus = Document(
        id="d", title="tecnm_cap05", source_type="pdf", filename="tecnm_cap05.pdf", page_count=3,
        stats={"source_id": "tecnm_cap05", "domain": "academic", "split": "train"},
    )  # fmt: skip
    source = stored_source(settings, corpus)
    assert source is not None and source.pdf_path == (raw / "train" / "academic" / "tecnm_cap05.pdf").resolve()
    assert source.filename == "tecnm_cap05.pdf"

    missing = Document(
        id="m",
        title="x",
        source_type="pdf",
        page_count=1,
        stats={"source_id": "x", "domain": "academic", "split": "train"},
    )
    assert stored_source(settings, missing) is None
    plain = Document(id="p", title="up", source_type="pdf", page_count=1, stats={})
    assert corpus_pdf(settings, plain) is None  # an upload has no corpus origin


def test_a_corpus_name_cannot_point_outside_the_raw_folder(tmp_path) -> None:
    raw = tmp_path / "raw"
    raw.mkdir()
    (tmp_path / "secret.pdf").write_bytes(b"%PDF-1.4")
    settings = Settings(_env_file=None, raw_dir=raw)
    sneaky = Document(
        id="s", title="s", source_type="pdf", page_count=1, stats={"split": "..", "domain": ".", "source_id": "secret"}
    )
    assert corpus_pdf(settings, sneaky) is None
