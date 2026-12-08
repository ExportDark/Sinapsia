"""Loads the datasets with their e5 embeddings (storage/embeddings) for training and evaluation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.core.config import BACKEND_DIR, get_settings
from app.schemas.labeling import Label
from app.services.ai.embeddings.e5 import MODEL_NAME

from .lexical import lexical_features

CLASSES = [label.value for label in Label]
CLASS_INDEX = {c: i for i, c in enumerate(CLASSES)}
EMBEDDINGS_DIR = BACKEND_DIR / "storage" / "embeddings"


@dataclass
class Split:
    rows: list[dict]
    X: np.ndarray  # (n, encoder dims) float32, normalized
    y: np.ndarray  # (n,) class indices
    lex: np.ndarray  # (n, N_FLAGS) float32 binary lexical flags
    token_rows: np.ndarray  # (n,) row of each sentence in tokens.npy / sentences.npy

    def __len__(self) -> int:
        return len(self.rows)

    def take(self, mask: np.ndarray) -> Split:
        return Split(
            [r for r, keep in zip(self.rows, mask, strict=True) if keep],
            self.X[mask], self.y[mask], self.lex[mask], self.token_rows[mask],
        )  # fmt: skip


def _read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def encoder_dir(model_name: str = MODEL_NAME) -> Path:
    """Folder with the sentence embeddings of an encoder: the default e5-small keeps `storage/embeddings/`, any
    other model goes in a folder named after it (written by `build_embeddings.py --model`)."""
    return EMBEDDINGS_DIR if model_name == MODEL_NAME else EMBEDDINGS_DIR / model_name.rsplit("/", 1)[-1]


def load_splits(model_name: str = MODEL_NAME) -> dict[str, Split]:
    """`train` (real + synthetic), `test_in` and `test_out`, each with its embedding matrix (of `model_name`)."""
    folder = encoder_dir(model_name)
    index = json.loads((folder / "sentences_index.json").read_text(encoding="utf-8"))
    matrix = np.load(folder / "sentences.npy")
    position = {item["id"]: i for i, item in enumerate(index)}
    out = {}
    for name in ("train", "test_in", "test_out"):
        rows = _read(get_settings().datasets_dir / f"{name}.jsonl")
        token_rows = np.array([position[r["id"]] for r in rows])
        y = np.array([CLASS_INDEX[r["label"]] for r in rows])
        out[name] = Split(rows, matrix[token_rows], y, lexical_features([r["text"] for r in rows]), token_rows)
    return out


def is_real(rows: list[dict]) -> np.ndarray:
    return np.array([r["label_source"] != "synthetic" for r in rows])
