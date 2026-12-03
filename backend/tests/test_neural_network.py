"""Folds without leakage, MLP and baseline smoke tests on synthetic vectors (no dataset, no network)."""

import numpy as np

from app.services.ai.neural_network import baseline, mlp
from app.services.ai.neural_network.folds import assign_folds, group_ids, near_duplicate_leakage


def _vectors(n: int, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    v = rng.normal(size=(n, 384)).astype(np.float32)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def test_near_duplicates_and_blocks_share_a_fold():
    vectors = _vectors(300)
    vectors[250] = vectors[3]  # exact duplicate of an early sentence, far away in the document
    labels = ["RULE", "OTHER"] * 150
    groups = group_ids(["a"] * 300, list(range(300)), [None] * 300, vectors)
    folds = assign_folds(labels, groups, seed=42)
    assert folds[250] == folds[3]
    assert near_duplicate_leakage(vectors, folds)["pairs_across_folds"] == 0
    assert all(len(set(folds[i : i + 25])) == 1 for i in range(0, 300, 25))  # one block, one fold


def test_list_items_stay_together():
    vectors = _vectors(60)
    intros = [None] * 60
    for i in (0, 30, 59):  # far apart in the document, same list introduction
        intros[i] = "El proveedor deberá:"
    groups = group_ids(["a"] * 60, list(range(60)), intros, vectors)
    assert groups[0] == groups[30] == groups[59]


def test_mlp_learns_and_logreg_predicts_all_classes():
    rng = np.random.default_rng(0)
    centers = _vectors(5, seed=1)
    y = np.repeat(np.arange(5), 40)
    X = (centers[y] + 0.15 * rng.normal(size=(200, 384))).astype(np.float32)
    X /= np.linalg.norm(X, axis=1, keepdims=True)
    w = np.ones(200, dtype=np.float32)
    result = mlp.train_mlp(X, y, w, X_val=X, y_val=y, epochs=30, seed=42)
    assert (mlp.predict_proba(result.model, X).argmax(1) == y).mean() > 0.95
    lr = baseline.train_logreg(X, y, w)
    assert baseline.predict_proba(lr, X).shape == (200, 5)
