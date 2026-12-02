"""multilingual-e5-small embeddings (DECISIONS §3): "passage: " prefix, L2-normalized, 384 dims."""

from __future__ import annotations

import numpy as np

MODEL_NAME = "intfloat/multilingual-e5-small"
PASSAGE_PREFIX = "passage: "
QUERY_PREFIX = "query: "
DIMENSIONS = 384


class E5Embedder:
    """Lazy wrapper over sentence-transformers; the model is loaded on the first call."""

    def __init__(self, model_name: str = MODEL_NAME, device: str = "cpu") -> None:
        self.model_name, self.device = model_name, device
        self._model = None

    @property
    def model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name, device=self.device)
        return self._model

    def embed(self, texts: list[str], prefix: str = PASSAGE_PREFIX, batch_size: int = 32) -> np.ndarray:
        """Normalized float32 matrix (len(texts), 384), rows in the order of `texts`."""
        if not texts:
            return np.zeros((0, DIMENSIONS), dtype=np.float32)
        vectors = self.model.encode(
            [prefix + " ".join(t.split()) for t in texts],
            batch_size=batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return vectors.astype(np.float32, copy=False)
