"""GET /graph, GET /nodes/{id}, GET and PATCH /relations/{id} on a graph built by the fake pipeline."""

from pipeline_fakes import TEXT

OTHER_TEXT = """Reglamento de la biblioteca

El usuario deberá devolver los libros en un plazo de siete días naturales.
"""


def _process(client, text: str, title: str) -> str:
    return client.post("/documents/text", json={"title": title, "text": text}).json()["document_id"]


def test_graph_in_cytoscape_format_whole_or_by_document(env) -> None:
    client, _, _ = env
    becas = _process(client, TEXT, "Becas")
    biblio = _process(client, OTHER_TEXT, "Biblioteca")

    whole = client.get("/graph").json()["elements"]
    assert len(whole["nodes"]) == 5 and len(whole["edges"]) == 1
    node = whole["nodes"][0]["data"]
    assert set(node) == {"id", "type", "label", "document_ids"}
    edge = whole["edges"][0]["data"]
    assert (edge["type"], edge["status"]) == ("INVOLVES", "PROPOSED") and set(edge) == {
        "id", "source", "target", "type", "status", "confidence"}  # fmt: skip

    only_biblio = client.get("/graph", params={"document_id": biblio}).json()["elements"]
    assert [n["data"]["document_ids"] for n in only_biblio["nodes"]] == [[biblio]]
    assert only_biblio["edges"] == []
    assert len(client.get("/graph", params={"document_id": becas}).json()["elements"]["nodes"]) == 4
    assert client.get("/graph", params={"document_id": "nope"}).status_code == 404


def test_node_detail_has_attributes_evidences_and_relations_both_ways(env) -> None:
    client, _, _ = env
    _process(client, TEXT, "Becas")
    edge = client.get("/graph").json()["elements"]["edges"][0]["data"]

    source = client.get(f"/nodes/{edge['source']}").json()
    assert source["type"] == "PROCESS" and source["aliases"] == [] and source["attributes"] == {}
    assert source["evidences"][0]["document_title"] == "Becas" and source["evidences"][0]["page"] == 1
    assert source["relations"] == [{"id": edge["id"], "type": "INVOLVES", "direction": "out",
                                    "other_node_id": edge["target"], "other_node_name": "Comité",
                                    "status": "PROPOSED"}]  # fmt: skip
    target = client.get(f"/nodes/{edge['target']}").json()
    assert target["relations"][0]["direction"] == "in"
    assert client.get("/nodes/nope").status_code == 404


def test_a_relation_is_accepted_or_rejected_by_a_person(env) -> None:
    client, _, _ = env
    _process(client, TEXT, "Becas")
    rel_id = client.get("/graph").json()["elements"]["edges"][0]["data"]["id"]

    rel = client.get(f"/relations/{rel_id}").json()
    assert rel["source"]["type"] == "PROCESS" and rel["target"]["name"] == "Comité"
    assert rel["origin"] == "chunk" and rel["evidences"][0]["quote"] == "El comité revisa"

    accepted = client.patch(f"/relations/{rel_id}", json={"status": "ACCEPTED"})
    assert accepted.status_code == 200 and accepted.json()["status"] == "ACCEPTED"
    assert client.get("/graph").json()["elements"]["edges"][0]["data"]["status"] == "ACCEPTED"
    assert client.patch(f"/relations/{rel_id}", json={"status": "REJECTED"}).json()["status"] == "REJECTED"
    # a review can be undone: back to PROPOSED
    assert client.patch(f"/relations/{rel_id}", json={"status": "PROPOSED"}).json()["status"] == "PROPOSED"
    assert client.patch(f"/relations/{rel_id}", json={"status": "MAYBE"}).status_code == 422
    assert client.patch("/relations/nope", json={"status": "ACCEPTED"}).status_code == 404
    assert client.get("/relations/nope").status_code == 404
