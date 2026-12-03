"""Neural heads over frozen e5 features (DECISIONS §3) and the shared training loop.

`build_mlp`: in_dim -> 256 -> 128 -> 5, dropout 0.3. `build_regularized_mlp`: in_dim -> 64 -> 5 (trained with weight
decay and label smoothing). `fit_model` is the loop every head uses: Adam, class-weighted cross entropy, early
stopping on macro F1 of a validation part (best epoch restored)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import torch
from sklearn.metrics import f1_score
from torch import nn

N_CLASSES = 5


def build_mlp(in_dim: int = 384, dropout: float = 0.3) -> nn.Module:
    return nn.Sequential(
        nn.Linear(in_dim, 256), nn.ReLU(), nn.Dropout(dropout),
        nn.Linear(256, 128), nn.ReLU(), nn.Dropout(dropout),
        nn.Linear(128, N_CLASSES),
    )  # fmt: skip


def build_regularized_mlp(in_dim: int, hidden: int = 64, dropout: float = 0.3) -> nn.Module:
    return nn.Sequential(nn.Linear(in_dim, hidden), nn.ReLU(), nn.Dropout(dropout), nn.Linear(hidden, N_CLASSES))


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


def predict_proba(model: nn.Module, inputs, batch_size: int = 512) -> np.ndarray:
    """Class probabilities. `inputs` is an array (plain MLP) or a tuple of tensors (any head)."""
    if isinstance(inputs, np.ndarray):
        inputs = (torch.from_numpy(inputs),)
    model.eval()
    out = []
    with torch.no_grad():
        for start in range(0, len(inputs[0]), batch_size):
            out.append(torch.softmax(model(*[t[start : start + batch_size] for t in inputs]), dim=1).numpy())
    return np.vstack(out) if out else np.zeros((0, N_CLASSES), dtype=np.float32)


def fit_model(
    model: nn.Module,
    inputs: tuple[torch.Tensor, ...],
    y: np.ndarray,
    sample_weight: np.ndarray,
    *,
    balanced: bool = True,
    val_inputs: tuple[torch.Tensor, ...] | None = None,
    y_val: np.ndarray | None = None,
    epochs: int = 100,
    patience: int = 10,
    batch_size: int = 64,
    lr: float = 1e-3,
    weight_decay: float = 0.0,
    label_smoothing: float = 0.0,
    seed: int = 42,
) -> TrainResult:
    """With a validation set: early stopping on macro F1 and the best epoch is restored; without one: exactly
    `epochs` epochs (used for the final model). `model(*batch_inputs)` must return logits."""
    rng = np.random.default_rng(seed)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=weight_decay)
    loss_fn = nn.CrossEntropyLoss(
        weight=class_weights(y, sample_weight) if balanced else None, reduction="none", label_smoothing=label_smoothing
    )
    yt, wt = torch.from_numpy(y), torch.from_numpy(sample_weight.astype(np.float32))
    best_f1, best_epoch, best_state, stale = -1.0, 0, None, 0
    for epoch in range(1, epochs + 1):
        model.train()
        order = torch.from_numpy(rng.permutation(len(y)))
        for start in range(0, len(y), batch_size):
            batch = order[start : start + batch_size]
            optimizer.zero_grad()
            per_item = loss_fn(model(*[t[batch] for t in inputs]), yt[batch])
            (per_item * wt[batch]).sum().div(wt[batch].sum().clamp_min(1e-9)).backward()
            optimizer.step()
        if val_inputs is None:
            continue
        pred = predict_proba(model, val_inputs).argmax(1)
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
    return TrainResult(
        model, best_epoch if val_inputs is not None else epochs, best_f1 if val_inputs is not None else None
    )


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
    seed: int = 42,
) -> TrainResult:
    torch.manual_seed(seed)
    model = build_mlp(X.shape[1])
    val = None if X_val is None else (torch.from_numpy(X_val),)
    return fit_model(
        model, (torch.from_numpy(X),), y, sample_weight, balanced=balanced, val_inputs=val, y_val=y_val,
        epochs=epochs, patience=patience, seed=seed,
    )  # fmt: skip
