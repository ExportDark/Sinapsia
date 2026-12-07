"""ChromaStore against a real, in-memory Chroma client (no files)."""

import chromadb
import numpy as np

from app.services.ai.rag.store import ChromaStore


def _vec(i: int) -> np.ndarray:
    v = np.zeros(384, dtype=np.float32)
    v[i] = 1.0
    return v


def test_chunks_are_replaced_per_document_and_nodes_reload_into_an_index() -> None:
    client = chromadb.EphemeralClient()
    for name in ("chunks", "nodes"):
        if name in [c.name for c in client.list_collections()]:
            client.delete_collection(name)
    store = ChromaStore(client=client)

    meta = {"document_id": "d1", "page_start": 1, "page_end": 1}
    store.replace_document_chunks("d1", ["a", "b"], ["uno", "dos"], np.stack([_vec(0), _vec(1)]), [meta, meta])
    store.replace_document_chunks("d2", ["c"], ["tres"], np.stack([_vec(2)]), [{**meta, "document_id": "d2"}])
    store.replace_document_chunks("d1", ["a"], ["uno bis"], np.stack([_vec(0)]), [meta])
    assert sorted(store.chunks.get()["ids"]) == ["a", "c"]
    store.delete_document_chunks("d1")
    assert store.chunks.get()["ids"] == ["c"]

    assert store.load_node_index().ids == []
    store.add_nodes([("n1", "RULE", "Regla", _vec(3)), ("n2", "ENTITY", "Actor", _vec(4))])
    index = store.load_node_index()
    assert sorted(index.ids) == ["n1", "n2"] and index.vectors.shape == (2, 384)
    assert index.candidates("RULE", _vec(3), 0.9, 5) == ["n1"]
    assert index.candidates("RULE", _vec(4), 0.9, 5) == [] and index.candidates("ENTITY", _vec(3), 0.9, 5) == []
    store.delete_nodes(["n1"])
    assert store.load_node_index().ids == ["n2"]


def test_query_chunks_returns_the_closest_first_and_filters_by_document() -> None:
    client = chromadb.EphemeralClient()
    for name in ("chunks", "nodes"):
        if name in [c.name for c in client.list_collections()]:
            client.delete_collection(name)
    store = ChromaStore(client=client)
    assert store.query_chunks(_vec(0), 3) == []
    near = _vec(0) * 0.9 + _vec(1) * 0.1
    store.replace_document_chunks(
        "d1", ["a", "b"], ["uno", "dos"], np.stack([_vec(0), _vec(1)]),
        [{"document_id": "d1"}, {"document_id": "d1"}],
    )  # fmt: skip
    store.replace_document_chunks(
        "d2", ["c"], ["tres"], np.stack([near / np.linalg.norm(near)]), [{"document_id": "d2"}]
    )
    assert store.query_chunks(_vec(0), 2) == ["a", "c"]
    assert store.query_chunks(_vec(0), 5, document_id="d2") == ["c"]
