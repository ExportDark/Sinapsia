"""Loads the datasets with their e5 embeddings (storage/embeddings) for training and evaluation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.core.config import BACKEND_DIR, get_settings
from app.schemas.labeling import Label

CLASSES = [label.value for label in Label]
CLASS_INDEX = {c: i for i, c in enumerate(CLASSES)}
EMBEDDINGS_DIR = BACKEND_DIR / "storage" / "embeddings"


@dataclass
class Split:
    rows: list[dict]
    X: np.ndarray  # (n, 384) float32, normalized
    y: np.ndarray  # (n,) class indices

    def __len__(self) -> int:
        return len(self.rows)

    def take(self, mask: np.ndarray) -> Split:
        return Split([r for r, keep in zip(self.rows, mask, strict=True) if keep], self.X[mask], self.y[mask])


def _read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def load_splits() -> dict[str, Split]:
    """`train` (real + synthetic), `test_in` and `test_out`, each with its embedding matrix."""
    index = json.loads((EMBEDDINGS_DIR / "sentences_index.json").read_text(encoding="utf-8"))
    matrix = np.load(EMBEDDINGS_DIR / "sentences.npy")
    position = {item["id"]: i for i, item in enumerate(index)}
    out = {}
    for name in ("train", "test_in", "test_out"):
        rows = _read(get_settings().datasets_dir / f"{name}.jsonl")
        X = matrix[[position[r["id"]] for r in rows]]
        y = np.array([CLASS_INDEX[r["label"]] for r in rows])
        out[name] = Split(rows, X, y)
    return out


def is_real(rows: list[dict]) -> np.ndarray:
    return np.array([r["label_source"] != "synthetic" for r in rows])
