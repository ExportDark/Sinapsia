"""multilingual-e5-small embeddings (DECISIONS §3): "passage: " prefix, L2-normalized, 384 dims."""

from __future__ import annotations

from collections import OrderedDict

import numpy as np

MODEL_NAME = "intfloat/multilingual-e5-small"
PASSAGE_PREFIX = "passage: "
QUERY_PREFIX = "query: "
DIMENSIONS = 384
CACHE_ENTRIES = 20_000  # vectors kept in memory: processing a document again (a retry) re-embeds the same texts


class E5Embedder:
    """Lazy wrapper over sentence-transformers; the model is loaded on the first call."""

    def __init__(self, model_name: str = MODEL_NAME, device: str | None = None) -> None:
        self.model_name, self.device = model_name, device  # device None: the GPU if there is one, else the CPU
        self._model = None
        self._cache: OrderedDict[tuple[str, str], np.ndarray] = OrderedDict()

    @property
    def model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            device = self.device
            if device is None:
                import torch

                device = "cuda" if torch.cuda.is_available() else "cpu"
            self._model = SentenceTransformer(self.model_name, device=device)
        return self._model

    def embed(self, texts: list[str], prefix: str = PASSAGE_PREFIX, batch_size: int = 32) -> np.ndarray:
        """Normalized float32 matrix (len(texts), 384), rows in the order of `texts`."""
        if not texts:
            return np.zeros((0, DIMENSIONS), dtype=np.float32)
        clean = [" ".join(t.split()) for t in texts]
        keys = [(prefix, t) for t in clean]
        missing = list(dict.fromkeys(k for k in keys if k not in self._cache))
        if missing:
            fresh = self.model.encode(
                [prefix + t for _, t in missing],
                batch_size=batch_size,
                normalize_embeddings=True,
                convert_to_numpy=True,
                show_progress_bar=False,
            ).astype(np.float32, copy=False)
            for key, vector in zip(missing, fresh, strict=True):
                self._cache[key] = vector
        vectors = np.stack([self._cache[k] for k in keys])
        for key in keys:
            self._cache.move_to_end(key)
        while len(self._cache) > CACHE_ENTRIES:
            self._cache.popitem(last=False)
        return vectors

    def token_states(
        self, texts: list[str], max_len: int = 128, batch_size: int = 32, prefix: str = PASSAGE_PREFIX
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Per-token last hidden states of the frozen model (the input of the attention head).

        Returns `(states, mask, ids)`: float16 (n, max_len, 384), bool (n, max_len) with True on real tokens
        (the attention mask) and int32 (n, max_len) token ids (to show which words the head looked at)."""
        import torch

        encoder, tokenizer = self.model[0].auto_model, self.model.tokenizer
        states = np.zeros((len(texts), max_len, DIMENSIONS), dtype=np.float16)
        mask = np.zeros((len(texts), max_len), dtype=bool)
        ids = np.zeros((len(texts), max_len), dtype=np.int32)
        encoder.eval()
        for start in range(0, len(texts), batch_size):
            batch = [prefix + " ".join(t.split()) for t in texts[start : start + batch_size]]
            enc = tokenizer(batch, padding=True, truncation=True, max_length=max_len, return_tensors="pt")
            with torch.no_grad():
                hidden = encoder(**enc.to(encoder.device)).last_hidden_state.cpu().numpy()
            width = hidden.shape[1]
            states[start : start + len(batch), :width] = hidden.astype(np.float16)
            mask[start : start + len(batch), :width] = enc["attention_mask"].numpy().astype(bool)
            ids[start : start + len(batch), :width] = enc["input_ids"].numpy()
        return states, mask, ids
