"""Logistic-regression baseline over the same embeddings (DECISIONS §3)."""

from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression


def train_logreg(
    X: np.ndarray, y: np.ndarray, sample_weight: np.ndarray, *, C: float = 10.0, balanced: bool = True, seed: int = 42
) -> LogisticRegression:
    model = LogisticRegression(C=C, max_iter=2000, class_weight="balanced" if balanced else None, random_state=seed)
    return model.fit(X, y, sample_weight=sample_weight)


def predict_proba(model: LogisticRegression, X: np.ndarray) -> np.ndarray:
    proba = np.zeros((len(X), 5), dtype=np.float32)
    proba[:, model.classes_] = model.predict_proba(X)
    return proba
