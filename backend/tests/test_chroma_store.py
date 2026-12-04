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

    assert store.load_node_index().ids == []
    store.add_nodes([("n1", "RULE", "Regla", _vec(3)), ("n2", "ENTITY", "Actor", _vec(4))])
    index = store.load_node_index()
    assert sorted(index.ids) == ["n1", "n2"] and index.vectors.shape == (2, 384)
    assert index.best("RULE", _vec(3)) == ("n1", 1.0)
    store.delete_nodes(["n1"])
    assert store.load_node_index().ids == ["n2"]
