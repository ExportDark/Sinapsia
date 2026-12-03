"""Wide & Deep head over the e5 embedding plus the lexical flags (DECISIONS §3, day 3 decisions).

`logits = linear(x) + deep(x)`: the wide part is a plain linear layer (it can learn the lexical flags directly,
like the logistic-regression baseline) and the deep part is one hidden layer that adds what is not linear."""

from __future__ import annotations

import torch
from torch import nn

from .mlp import N_CLASSES


class WideDeep(nn.Module):
    def __init__(self, in_dim: int, hidden: int = 64, dropout: float = 0.3) -> None:
        super().__init__()
        self.wide = nn.Linear(in_dim, N_CLASSES)
        self.deep = nn.Sequential(
            nn.Linear(in_dim, hidden), nn.ReLU(), nn.Dropout(dropout), nn.Linear(hidden, N_CLASSES)
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.wide(x) + self.deep(x)
