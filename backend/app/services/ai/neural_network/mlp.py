"""MLP classifier over e5 embeddings (DECISIONS §3): 384 -> 256 -> 128 -> 5, dropout 0.3, class-weighted CE."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import torch
from sklearn.metrics import f1_score
from torch import nn

N_CLASSES = 5


def build_mlp(dropout: float = 0.3) -> nn.Module:
    return nn.Sequential(
        nn.Linear(384, 256), nn.ReLU(), nn.Dropout(dropout),
        nn.Linear(256, 128), nn.ReLU(), nn.Dropout(dropout),
        nn.Linear(128, N_CLASSES),
    )  # fmt: skip


@dataclass
class TrainResult:
    model: nn.Module
    best_epoch: int
    val_f1: float | None


def class_weights(y: np.ndarray, sample_weight: np.ndarray) -> torch.Tensor:
    """Inverse-frequency weights (balanced), counting each sample by its own weight."""
    totals = np.array([sample_weight[y == c].sum() for c in range(N_CLASSES)])
    weights = sample_weight.sum() / (N_CLASSES * np.maximum(totals, 1e-9))
    return torch.tensor(weights, dtype=torch.float32)


def predict_proba(model: nn.Module, X: np.ndarray) -> np.ndarray:
    model.eval()
    with torch.no_grad():
        return torch.softmax(model(torch.from_numpy(X)), dim=1).numpy()


def train_mlp(
    X: np.ndarray,
    y: np.ndarray,
    sample_weight: np.ndarray,
    *,
    balanced: bool = True,
    X_val: np.ndarray | None = None,
    y_val: np.ndarray | None = None,
    epochs: int = 100,
    patience: int = 10,
    batch_size: int = 64,
    lr: float = 1e-3,
    seed: int = 42,
) -> TrainResult:
    """Adam + weighted CrossEntropy. With a validation set: early stopping on macro-F1 and the best epoch is
    restored; without one: exactly `epochs` epochs (used for the final model)."""
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    model = build_mlp()
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    loss_fn = nn.CrossEntropyLoss(weight=class_weights(y, sample_weight) if balanced else None, reduction="none")
    Xt, yt, wt = torch.from_numpy(X), torch.from_numpy(y), torch.from_numpy(sample_weight.astype(np.float32))
    best_f1, best_epoch, best_state, stale = -1.0, 0, None, 0
    for epoch in range(1, epochs + 1):
        model.train()
        order = torch.from_numpy(rng.permutation(len(X)))
        for start in range(0, len(X), batch_size):
            batch = order[start : start + batch_size]
            optimizer.zero_grad()
            per_item = loss_fn(model(Xt[batch]), yt[batch])
            (per_item * wt[batch]).sum().div(wt[batch].sum().clamp_min(1e-9)).backward()
            optimizer.step()
        if X_val is None:
            continue
        pred = predict_proba(model, X_val).argmax(1)
        f1 = f1_score(y_val, pred, average="macro", labels=list(range(N_CLASSES)), zero_division=0)
        if f1 > best_f1 + 1e-4:
            best_f1, best_epoch, stale = f1, epoch, 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            stale += 1
            if stale >= patience:
                break
    if best_state is not None:
        model.load_state_dict(best_state)
    return TrainResult(model, best_epoch if X_val is not None else epochs, best_f1 if X_val is not None else None)
