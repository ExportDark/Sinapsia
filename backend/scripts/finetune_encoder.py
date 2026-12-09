"""Day 8: fine-tune the sentence encoder end to end and measure it with the same protocol as the frozen heads.

Usage (from backend/):
    python scripts/finetune_encoder.py --encoder intfloat/multilingual-e5-small --tag small
    python scripts/finetune_encoder.py --encoder intfloat/multilingual-e5-base --tag base --epochs 3

Model: encoder (mean pooling) + the 17 lexical flags -> MLP -> two heads, the 5 classes and "useful vs OTHER"
(multitask: the binary decision is the one the chunk filter uses). Loss: class-balanced cross entropy with label
smoothing + 0.5 x binary cross entropy; synthetic sentences weigh 1.0 like in `mlp_lex_syn1.0`.

Protocol (DECISIONS «Decisiones del día 8»): the same folds and leave-one-domain-out as `train_nn.py`, REAL sentences
only for evaluation, a fixed number of epochs (no early stopping: it would need an inner split per fit), one seed.
Score = mean of the cross-validation macro F1 and the leave-one-domain-out macro F1, comparable with the
`mlp_lex_syn1.0` seed 42 on frozen e5 of the same round. The test sets are never used here.
Every finished fit is saved, so an interrupted run resumes.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
warnings.filterwarnings("ignore")

import numpy as np  # noqa: E402
import torch  # noqa: E402
from torch import nn  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.services.ai.embeddings.e5 import MODEL_NAME, PASSAGE_PREFIX  # noqa: E402
from app.services.ai.neural_network.data import CLASSES, Split, is_real, load_splits  # noqa: E402
from app.services.ai.neural_network.metrics import summarize  # noqa: E402
from app.services.ai.neural_network.mlp import class_weights  # noqa: E402

N_FOLDS = 5
OTHER_INDEX = CLASSES.index("OTHER")
LABEL_SMOOTHING = 0.05
BINARY_WEIGHT = 0.5
MAX_LEN = 128


class FineTuned(nn.Module):
    """Encoder with mean pooling, the lexical flags and two heads (5 classes, useful vs OTHER)."""

    def __init__(self, encoder_name: str, n_flags: int, hidden: int = 256, dropout: float = 0.3) -> None:
        super().__init__()
        from transformers import AutoModel

        self.encoder = AutoModel.from_pretrained(encoder_name)
        dim = self.encoder.config.hidden_size
        self.norm = nn.LayerNorm(dim + n_flags)
        self.body = nn.Sequential(nn.Linear(dim + n_flags, hidden), nn.ReLU(), nn.Dropout(dropout))
        self.classes = nn.Linear(hidden, len(CLASSES))
        self.useful = nn.Linear(hidden, 1)

    def forward(self, input_ids, attention_mask, flags):
        states = self.encoder(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
        mask = attention_mask.unsqueeze(-1).to(states.dtype)
        pooled = (states * mask).sum(1) / mask.sum(1).clamp_min(1.0)
        hidden = self.body(self.norm(torch.cat([pooled, flags], dim=1)))
        return self.classes(hidden), self.useful(hidden).squeeze(1)


def encode(tokenizer, texts: list[str]):
    return tokenizer(
        [PASSAGE_PREFIX + " ".join(t.split()) for t in texts],
        padding=True,
        truncation=True,
        max_length=MAX_LEN,
        return_tensors="pt",
    )


def predict(model: FineTuned, tokenizer, texts: list[str], flags: np.ndarray, batch_size: int = 64) -> np.ndarray:
    """(n, 5) class probabilities; sentences sorted by length so batches need little padding."""
    model.eval()
    order = np.argsort([len(t) for t in texts])
    out = np.zeros((len(texts), len(CLASSES)), dtype=np.float32)
    with torch.no_grad():
        for start in range(0, len(texts), batch_size):
            idx = order[start : start + batch_size]
            enc = encode(tokenizer, [texts[i] for i in idx])
            logits, _ = model(enc["input_ids"], enc["attention_mask"], torch.from_numpy(flags[idx]))
            out[idx] = torch.softmax(logits, dim=1).numpy()
    return out


def fit(encoder_name: str, tokenizer, train: Split, seed: int, epochs: int, lr: float, batch_size: int) -> FineTuned:
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    model = FineTuned(encoder_name, train.lex.shape[1])
    weight = np.ones(len(train), dtype=np.float32)  # synthetic sentences weigh 1.0 (the `syn1.0` configurations)
    loss_fn = nn.CrossEntropyLoss(
        weight=class_weights(train.y, weight), reduction="none", label_smoothing=LABEL_SMOOTHING
    )
    useful = torch.from_numpy((train.y != OTHER_INDEX).astype(np.float32))
    y = torch.from_numpy(train.y)
    texts = [r["text"] for r in train.rows]
    flags = torch.from_numpy(train.lex)
    encoder_params = list(model.encoder.parameters())
    head_params = [p for n, p in model.named_parameters() if not n.startswith("encoder.")]
    optimizer = torch.optim.AdamW(
        [{"params": encoder_params, "lr": lr}, {"params": head_params, "lr": 1e-3}], weight_decay=0.01
    )
    steps = epochs * ((len(train) + batch_size - 1) // batch_size)
    warmup = max(1, steps // 10)
    scheduler = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda s: (s + 1) / warmup if s < warmup else max(0.0, (steps - s) / (steps - warmup))
    )
    for _ in range(epochs):
        model.train()
        order = rng.permutation(len(train))
        for start in range(0, len(train), batch_size):
            idx = order[start : start + batch_size]
            enc = encode(tokenizer, [texts[i] for i in idx])
            logits, useful_logit = model(enc["input_ids"], enc["attention_mask"], flags[idx])
            loss = loss_fn(logits, y[idx]).mean() + BINARY_WEIGHT * nn.functional.binary_cross_entropy_with_logits(
                useful_logit, useful[idx]
            )
            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            scheduler.step()
    return model


def macro_f1_present(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    from sklearn.metrics import f1_score

    return float(f1_score(y_true, y_pred, labels=sorted(set(y_true.tolist())), average="macro", zero_division=0))


def binary_scores(y: np.ndarray, probs: np.ndarray) -> dict:
    """Useful vs OTHER from the 5-class probabilities: accuracy and F1 of each of the two classes."""
    truth, pred = y != OTHER_INDEX, probs.argmax(1) != OTHER_INDEX
    scores = {"accuracy": float((truth == pred).mean())}
    for name, flag in (("useful", True), ("other", False)):
        tp = int(((truth == flag) & (pred == flag)).sum())
        fp = int(((truth != flag) & (pred == flag)).sum())
        fn = int(((truth == flag) & (pred != flag)).sum())
        scores[f"f1_{name}"] = 2 * tp / (2 * tp + fp + fn) if tp else 0.0
    scores["f1_macro"] = (scores["f1_useful"] + scores["f1_other"]) / 2
    return scores


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--encoder", default=MODEL_NAME)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--lr", type=float, default=3e-5)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--threads", type=int, default=12)
    parser.add_argument("--limit", type=int, default=0, help="first N fits only (a timing probe)")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    torch.set_num_threads(args.threads)
    from transformers import AutoTokenizer

    train = load_splits(MODEL_NAME)["train"]  # rows, flags and labels; the frozen embeddings are not used
    tokenizer = AutoTokenizer.from_pretrained(args.encoder)
    real = is_real(train.rows)
    folds = np.array([r["fold"] if r["fold"] is not None else -1 for r in train.rows])
    domains = np.array([r["domain"] for r in train.rows])
    out_dir = get_settings().reports_dir / "day8ft"
    out_dir.mkdir(parents=True, exist_ok=True)
    state_path = out_dir / f"fits_{args.tag}.json"
    done = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    oof_dir = BACKEND_DIR / "storage" / "oof_day8ft"
    oof_dir.mkdir(parents=True, exist_ok=True)

    jobs = [("cv", str(f), real & (folds == f)) for f in range(N_FOLDS)]
    jobs += [("lodo", d, real & (domains == d)) for d in sorted(set(domains[real].tolist()))]
    started = time.time()
    for n, (kind, key, held) in enumerate(jobs, start=1):
        name = f"{kind}:{key}"
        if name in done:
            continue
        if args.limit and n > args.limit:
            break
        t0 = time.time()
        model = fit(args.encoder, tokenizer, train.take(~held), args.seed, args.epochs, args.lr, args.batch_size)
        fit_seconds = time.time() - t0
        eval_split = train.take(held)
        t1 = time.time()
        probs = predict(model, tokenizer, [r["text"] for r in eval_split.rows], eval_split.lex)
        infer_ms = 1000 * (time.time() - t1) / max(1, len(eval_split))
        np.save(oof_dir / f"{args.tag}_{kind}_{key}.npy", probs)
        done[name] = {
            "n": int(held.sum()),
            "macro_f1": macro_f1_present(eval_split.y, probs.argmax(1)),
            "fit_seconds": fit_seconds,
            "infer_ms_per_sentence": infer_ms,
        }
        state_path.write_text(json.dumps(done, indent=1), encoding="utf-8", newline="\n")
        print(
            f"[{n}/{len(jobs)}] {name}: macro-F1 {done[name]['macro_f1']:.3f} (n={done[name]['n']}) "
            f"fit {fit_seconds:.0f} s, {infer_ms:.1f} ms/sentence  ({time.time() - started:.0f} s en total)",
            flush=True,
        )
    if len(done) < len(jobs):
        print("incompleto: vuelve a correr para seguir")
        return 0

    # Summary on the real sentences, out of fold
    order = np.where(real)[0]
    position = {int(i): k for k, i in enumerate(order)}
    cv_probs = np.zeros((len(order), len(CLASSES)), dtype=np.float32)
    for f in range(N_FOLDS):
        idx = np.where(real & (folds == f))[0]
        cv_probs[[position[int(i)] for i in idx]] = np.load(oof_dir / f"{args.tag}_cv_{f}.npy")
    y_real = train.y[real]
    cv = summarize(y_real, cv_probs.argmax(1))
    lodo = {d: done[f"lodo:{d}"]["macro_f1"] for d in sorted(set(domains[real].tolist()))}
    lodo_mean = float(np.mean(list(lodo.values())))
    summary = {
        "encoder": args.encoder,
        "epochs": args.epochs,
        "lr": args.lr,
        "seed": args.seed,
        "cv_macro_f1": cv["macro_f1"],
        "lodo_macro_f1": lodo_mean,
        "score": (cv["macro_f1"] + lodo_mean) / 2,
        "lodo_by_domain": lodo,
        "recall": {c: cv["per_class"][c]["recall"] for c in CLASSES},
        "binary": binary_scores(y_real, cv_probs),
        "infer_ms_per_sentence": float(np.mean([v["infer_ms_per_sentence"] for v in done.values()])),
        "fit_seconds_mean": float(np.mean([v["fit_seconds"] for v in done.values()])),
    }
    (out_dir / f"summary_{args.tag}.json").write_text(json.dumps(summary, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
