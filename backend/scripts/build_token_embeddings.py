"""Per-token hidden states of the frozen e5-small for the attention head (day 3, DECISIONS §3).

Usage (from backend/):  python scripts/build_token_embeddings.py
Writes, next to sentences.npy and in the same row order (sentences_index.json), in `storage/embeddings/`
(out of git, regenerable): tokens.npy (float16, n x 128 x 384), tokens_mask.npy and tokens_ids.npy.
Processes in batches and writes each block straight into a memory-mapped file.
"""

from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
warnings.filterwarnings("ignore")

import numpy as np  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.services.ai.embeddings.e5 import DIMENSIONS, E5Embedder  # noqa: E402

MAX_LEN = 128  # covers 98.8 % of the sentences untruncated
STEP = 256


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    out = BACKEND_DIR / "storage" / "embeddings"
    index = json.loads((out / "sentences_index.json").read_text(encoding="utf-8"))
    texts = {}
    for split in ("train", "test_in", "test_out"):
        for line in (get_settings().datasets_dir / f"{split}.jsonl").read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            texts[row["id"]] = row["text"]
    ordered = [texts[item["id"]] for item in index]
    embedder = E5Embedder()
    _ = embedder.model
    states = np.lib.format.open_memmap(
        out / "tokens.npy", mode="w+", dtype=np.float16, shape=(len(ordered), MAX_LEN, DIMENSIONS)
    )
    mask = np.zeros((len(ordered), MAX_LEN), dtype=bool)
    ids = np.zeros((len(ordered), MAX_LEN), dtype=np.int32)
    started = time.time()
    for start in range(0, len(ordered), STEP):
        s, m, i = embedder.token_states(ordered[start : start + STEP], max_len=MAX_LEN)
        states[start : start + len(s)], mask[start : start + len(s)], ids[start : start + len(s)] = s, m, i
        print(f"  {min(start + STEP, len(ordered))}/{len(ordered)}  {time.time() - started:.0f} s", flush=True)
    states.flush()
    np.save(out / "tokens_mask.npy", mask)
    np.save(out / "tokens_ids.npy", ids)
    sentence_matrix = np.load(out / "sentences.npy")
    mean_pool = (states[:200].astype(np.float32) * mask[:200, :, None]).sum(1) / mask[:200].sum(1, keepdims=True)
    mean_pool /= np.linalg.norm(mean_pool, axis=1, keepdims=True)
    print(
        f"comprobación: coseno medio entre el promedio de tokens y sentences.npy = {(mean_pool * sentence_matrix[:200]).sum(1).mean():.4f}"
    )
    print(f"listo en {time.time() - started:.0f} s; tokens.npy {(out / 'tokens.npy').stat().st_size / 2**20:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
