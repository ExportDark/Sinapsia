"""GET /nodes/{id}/impact: BFS over incoming (dependents) and outgoing (affected) relations, REJECTED skipped."""

from app.models import Node, Relation


def _graph(factory) -> None:
    """R -CONSTRAINS-> P1 -PRECEDES-> P2 -PRECEDES-> P3; X -EXCEPTION_TO-> R (proposed); Y -EXCEPTION_TO-> R (rejected)."""
    with factory() as s:
        for nid, kind in [("R", "RULE"), ("P1", "PROCESS"), ("P2", "PROCESS"), ("P3", "PROCESS"),
                          ("X", "EXCEPTION"), ("Y", "EXCEPTION")]:  # fmt: skip
            s.add(Node(id=nid, type=kind, name=f"Nodo {nid}", normalized_name=f"nodo {nid.lower()}"))
        s.flush()
        for rid, src, kind, tgt, status in [
            ("r1", "R", "CONSTRAINS", "P1", "PROPOSED"),
            ("r2", "P1", "PRECEDES", "P2", "ACCEPTED"),
            ("r3", "P2", "PRECEDES", "P3", "PROPOSED"),
            ("r4", "X", "EXCEPTION_TO", "R", "PROPOSED"),
            ("r5", "Y", "EXCEPTION_TO", "R", "REJECTED"),
        ]:
            s.add(Relation(id=rid, source_id=src, type=kind, target_id=tgt, status=status))
        s.commit()


def test_dependents_walk_incoming_relations_and_affected_outgoing_ones(env) -> None:
    client, factory, _ = env
    _graph(factory)
    impact = client.get("/nodes/P2/impact").json()
    assert impact["node_id"] == "P2" and impact["depth"] == 2
    assert [(d["id"], d["distance"], d["path"], d["relation_type"]) for d in impact["dependents"]] == [
        ("P1", 1, ["P2", "P1"], "PRECEDES"),
        ("R", 2, ["P2", "P1", "R"], "CONSTRAINS"),
    ]
    assert [(a["id"], a["distance"]) for a in impact["affected"]] == [("P3", 1)]
    assert impact["affected"][0]["name"] == "Nodo P3" and impact["affected"][0]["type"] == "PROCESS"


def test_depth_direction_and_rejected_relations(env) -> None:
    client, factory, _ = env
    _graph(factory)
    deep = client.get("/nodes/P2/impact", params={"depth": 5, "direction": "dependents"}).json()
    assert [d["id"] for d in deep["dependents"]] == ["P1", "R", "X"]  # Y's relation was rejected
    assert deep["affected"] == []
    affected = client.get("/nodes/X/impact", params={"direction": "affected", "depth": 1}).json()
    assert [a["id"] for a in affected["affected"]] == ["R"] and affected["dependents"] == []
    assert client.get("/nodes/P2/impact", params={"depth": 6}).status_code == 422
    assert client.get("/nodes/P2/impact", params={"direction": "up"}).status_code == 422
    assert client.get("/nodes/nope/impact").status_code == 404
