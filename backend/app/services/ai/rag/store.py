"""ChromaDB collections `chunks` and `nodes` (DECISIONS §15.9): cosine space, our own e5 embeddings, ids = SQLite ids.

The pipeline writes here; RAG (day 5) reads `chunks`. The client is created lazily so tests can pass their own."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import numpy as np

from app.services.ai.knowledge.engine import NodeIndex

BATCH = 500


class ChromaStore:
    def __init__(self, path: Path | None = None, client=None) -> None:
        if client is None:
            import chromadb

            client = chromadb.PersistentClient(path=str(path))
        self.client = client
        self.chunks = client.get_or_create_collection("chunks", metadata={"hnsw:space": "cosine"})
        self.nodes = client.get_or_create_collection("nodes", metadata={"hnsw:space": "cosine"})

    # ------------------------------------------------------------------ chunks

    def replace_document_chunks(
        self, document_id: str, ids: Sequence[str], texts: Sequence[str], vectors: np.ndarray, metas: Sequence[dict]
    ) -> None:
        self.chunks.delete(where={"document_id": document_id})
        for start in range(0, len(ids), BATCH):
            end = start + BATCH
            self.chunks.add(
                ids=list(ids[start:end]),
                embeddings=np.asarray(vectors[start:end], dtype=np.float32).tolist(),
                documents=list(texts[start:end]),
                metadatas=list(metas[start:end]),
            )

    def delete_document_chunks(self, document_id: str) -> None:
        self.chunks.delete(where={"document_id": document_id})

    def query_chunks(self, vector: np.ndarray, k: int, document_id: str | None = None) -> list[str]:
        """Ids of the `k` chunks closest to `vector` (a "query: " embedding), optionally within one document."""
        total = self.chunks.count()
        if total == 0:
            return []
        result = self.chunks.query(
            query_embeddings=[np.asarray(vector, dtype=np.float32).tolist()],
            n_results=min(k, total),
            where={"document_id": document_id} if document_id else None,
        )
        return list(result["ids"][0])

    # ------------------------------------------------------------------ nodes

    def add_nodes(self, nodes: Sequence[tuple[str, str, str, np.ndarray]]) -> None:
        """`(id, type, "name. description", vector)` of new nodes."""
        for start in range(0, len(nodes), BATCH):
            batch = nodes[start : start + BATCH]
            self.nodes.upsert(
                ids=[n[0] for n in batch],
                embeddings=[np.asarray(n[3], dtype=np.float32).tolist() for n in batch],
                documents=[n[2] for n in batch],
                metadatas=[{"node_id": n[0], "type": n[1]} for n in batch],
            )

    def delete_nodes(self, node_ids: Sequence[str]) -> None:
        if node_ids:
            self.nodes.delete(ids=list(node_ids))

    def load_node_index(self) -> NodeIndex:
        """Every stored node vector, for fusion across documents."""
        index = NodeIndex()
        data = self.nodes.get(include=["embeddings", "metadatas"])
        if len(data["ids"]):
            vectors = np.asarray(data["embeddings"], dtype=np.float32)
            index = NodeIndex(dim=vectors.shape[1])
            index.ids = list(data["ids"])
            index.types = [m["type"] for m in data["metadatas"]]
            index.vectors = vectors
        return index
