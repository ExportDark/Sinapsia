"""The system's sentence classifier: a seed ensemble of the chosen network head (DECISIONS §3, day 3 and day 7).

`trained_models/classifier_v2.pt` holds the state dicts of the seeds, the configuration, the chunk-filter
threshold and the metadata that tie it to the pieces it was trained with (flags, guide, embedding model).
Input: e5 embedding (dims of the model in the metadata: 1024 for e5-large; v1 used e5-small, 384) + lexical flags
(17); output: probabilities over the 5 classes, averaged over the seeds. The classifier embeds with its own
encoder, read from the metadata: RAG and the knowledge engine keep e5-small."""

from __future__ import annotations

import hashlib
import json
import threading
from pathlib import Path

import numpy as np
import torch
from torch import nn

from app.core.config import get_settings

from . import lexical, mlp
from .data import CLASSES
from .wide_deep import WideDeep

DEFAULT_FILE = "classifier_v2.pt"
V1_FILE = "classifier_v1.pt"  # day 3: e5-small, kept to compare


def build_head(config: dict, in_dim: int) -> nn.Module:
    """The network of a configuration (`kind`: mlp | mlpreg | widedeep, see scripts/train_nn.py)."""
    if config["kind"] == "mlp":
        return mlp.build_mlp(in_dim)
    if config["kind"] == "mlpreg":
        return mlp.build_regularized_mlp(in_dim, config["hidden"], config["dropout"])
    if config["kind"] == "widedeep":
        return WideDeep(in_dim, config["hidden"], config["dropout"])
    raise ValueError(f"unknown head kind {config['kind']!r}")


def flags_version() -> str:
    """Hash of what the lexical flags compute (names, regex sources and regex options, in order): the classifier
    was trained with exactly these flags. It hashes the patterns, not the file, so comments or formatting in
    lexical.py do not invalidate the model; changing a pattern does (retrain)."""
    spec = [[name, pattern.pattern, int(pattern.flags)] for name, pattern in lexical.FLAGS.items()]
    return hashlib.sha256(json.dumps(spec, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


class SentenceClassifier:
    def __init__(self, models: list[nn.Module], metadata: dict, embedder=None) -> None:
        self.models = models
        self.metadata = metadata
        self.threshold: float = metadata["threshold"]
        self._embedder = embedder
        self._embedder_lock = threading.Lock()

    @classmethod
    def load(cls, path: Path | None = None, embedder=None) -> SentenceClassifier:
        path = path or get_settings().trained_models_dir / DEFAULT_FILE
        saved = torch.load(path, map_location="cpu", weights_only=False)
        metadata = saved["metadata"]
        if metadata["flags"]["version"] != flags_version():
            raise ValueError("the lexical flags changed since this classifier was trained: retrain it")
        models = []
        for state in saved["state_dicts"]:
            model = build_head(metadata["config"], metadata["in_dim"])
            model.load_state_dict(state)
            models.append(model.eval())
        return cls(models, metadata, embedder)

    @property
    def embedder(self):
        with self._embedder_lock:  # the warm-up thread and a job may ask at the same time: load it once
            if self._embedder is None:
                from app.services.ai.embeddings.e5 import MODEL_NAME, E5Embedder

                self._embedder = E5Embedder(self.metadata.get("embedding_model", MODEL_NAME))
            return self._embedder

    def features(self, texts: list[str]) -> np.ndarray:
        return np.hstack([self.embedder.embed(texts), lexical.lexical_features(texts)])

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        """(len(texts), 5) probabilities in the order of `CLASSES`, averaged over the seeds."""
        if not texts:
            return np.zeros((0, len(CLASSES)), dtype=np.float32)
        x = (torch.from_numpy(self.features(texts)),)
        return np.mean([mlp.predict_proba(m, x) for m in self.models], axis=0)

    def predict(self, texts: list[str]) -> list[tuple[str, float]]:
        probs = self.predict_proba(texts)
        return [(CLASSES[i], float(p[i])) for p, i in zip(probs, probs.argmax(1), strict=True)]
