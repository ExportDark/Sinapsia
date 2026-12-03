"""Leakage-free cross-validation folds over the real train sentences (DECISIONS §4).

Sentences that sit together or say almost the same thing must land in the same fold, or the held-out part
is not really unseen. Two sentences share a group when they (a) come from the same document within a
window of `BLOCK` consecutive sentences, (b) hang from the same list introduction, or (c) are near
duplicates in embedding space (cosine >= `NEAR_DUPLICATE`). Groups are then spread over the folds with
`StratifiedGroupKFold`, which keeps the class balance as even as the groups allow.
"""

from __future__ import annotations

import numpy as np
from sklearn.model_selection import StratifiedGroupKFold

N_FOLDS = 5
BLOCK = 25  # consecutive sentences of one document that always travel together
NEAR_DUPLICATE = 0.95  # e5 cosine: unrelated Spanish sentences sit around 0.75-0.85, paraphrases above 0.93


class _UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))

    def find(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def union(self, a: int, b: int) -> None:
        self.parent[self.find(a)] = self.find(b)


def group_ids(
    doc_ids: list[str], ordinals: list[int], list_intros: list[str | None], vectors: np.ndarray
) -> np.ndarray:
    """One group id per sentence (see the module docstring)."""
    n = len(doc_ids)
    uf = _UnionFind(n)
    first: dict[tuple, int] = {}
    for i in range(n):
        keys = [("block", doc_ids[i], ordinals[i] // BLOCK)]
        if list_intros[i]:
            keys.append(("list", doc_ids[i], list_intros[i]))
        for key in keys:
            if key in first:
                uf.union(i, first[key])
            else:
                first[key] = i
    sims = vectors @ vectors.T
    np.fill_diagonal(sims, 0.0)
    for i, j in zip(*np.where(np.triu(sims >= NEAR_DUPLICATE)), strict=True):
        uf.union(int(i), int(j))
    roots = np.array([uf.find(i) for i in range(n)])
    _, groups = np.unique(roots, return_inverse=True)
    return groups


def assign_folds(labels: list[str], groups: np.ndarray, seed: int, n_folds: int = N_FOLDS) -> np.ndarray:
    folds = np.full(len(labels), -1)
    splitter = StratifiedGroupKFold(n_splits=n_folds, shuffle=True, random_state=seed)
    for fold, (_, held_out) in enumerate(splitter.split(np.zeros(len(labels)), labels, groups)):
        folds[held_out] = fold
    return folds


def near_duplicate_leakage(vectors: np.ndarray, folds: np.ndarray, threshold: float = NEAR_DUPLICATE) -> dict:
    """How much of the held-out data has a near duplicate in the training part (rows and pairs)."""
    sims = vectors @ vectors.T
    np.fill_diagonal(sims, 0.0)
    close = sims >= threshold
    other_fold = folds[:, None] != folds[None, :]
    return {
        "threshold": threshold,
        "pairs": int(np.triu(close).sum()),
        "pairs_across_folds": int(np.triu(close & other_fold).sum()),
        "rows_with_neighbour_in_other_fold": float((close & other_fold).any(axis=1).mean()),
    }
