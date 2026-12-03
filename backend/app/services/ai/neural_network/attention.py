"""Attention-pooling head over the frozen per-token hidden states of e5-small (day 3, DECISIONS §3).

A trainable query vector scores every token (masked softmax) and the weighted sum of the token states is the
sentence vector -> Linear 384->128 + ReLU + dropout 0.3 -> Linear 128->5. Variant: the lexical flags are
concatenated right before the last layer. The attention weights say which words the network looked at.
"""

from __future__ import annotations

import numpy as np
import torch
from torch import nn

from .data import EMBEDDINGS_DIR
from .lexical import N_FLAGS

DIM = 384


class TokenStore:
    """The token states, mask and ids of every sentence (storage/embeddings/tokens*.npy), indexed by row."""

    _cache: TokenStore | None = None

    def __init__(self) -> None:
        self.states = torch.from_numpy(np.load(EMBEDDINGS_DIR / "tokens.npy"))  # float16 (n, 128, 384)
        self.mask = torch.from_numpy(np.load(EMBEDDINGS_DIR / "tokens_mask.npy"))
        self.ids = np.load(EMBEDDINGS_DIR / "tokens_ids.npy")
        # Per-dimension mean and std of the token states (no labels involved): e5 states have norm ~5 and a large
        # common component, which makes the head hard to train; the head standardizes with these.
        real_tokens = self.states[self.mask].float()
        self.mean, self.std = real_tokens.mean(0), real_tokens.std(0).clamp_min(1e-6)

    @classmethod
    def get(cls) -> TokenStore:
        if cls._cache is None:
            cls._cache = cls()
        return cls._cache


class AttentionHead(nn.Module):
    def __init__(self, store: TokenStore, use_lexical: bool, dropout: float = 0.3) -> None:
        super().__init__()
        self.store, self.use_lexical = store, use_lexical
        self.query = nn.Parameter(torch.randn(DIM) * 0.02)
        self.hidden = nn.Sequential(nn.Linear(DIM, 128), nn.ReLU(), nn.Dropout(dropout))
        self.out = nn.Linear(128 + (N_FLAGS if use_lexical else 0), 5)

    def attend(self, rows: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        """Pooled sentence vectors (B, 384) and attention weights (B, L) of the sentences at `rows`."""
        mask = self.store.mask[rows]
        width = int(mask.any(0).nonzero().max()) + 1
        states, mask = (self.store.states[rows, :width].float() - self.store.mean) / self.store.std, mask[:, :width]
        scores = (states @ self.query) / DIM**0.5
        weights = torch.softmax(scores.masked_fill(~mask, float("-inf")), dim=1)
        return (weights.unsqueeze(-1) * states).sum(1), weights

    def forward(self, rows: torch.Tensor, lex: torch.Tensor) -> torch.Tensor:
        pooled, _ = self.attend(rows)
        h = self.hidden(pooled)
        return self.out(torch.cat([h, lex], dim=1) if self.use_lexical else h)
