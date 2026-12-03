"""Day 3: compare heads with leakage-free cross-validation and leave-one-domain-out (DECISIONS §3, §12).

Usage (from backend/):
    python scripts/train_nn.py cv [--only attn,mlp_lex]   # configurations x 3 seeds -> reports/day3/cv_results.json
Heads: logistic regression, MLP and attention over tokens, each with and without the lexical flags, with
synthetic sentences weighted 0, 0.3 and 1. Already finished configurations are skipped (resumable).

Evaluation always uses REAL sentences only (synthetic ones are added to the training part of each split).
Early stopping uses an inner, group-aware split of the real training sentences, never the held-out fold.
Configurations are ranked by the mean of the cross-validation macro F1 and the leave-one-domain-out
macro F1, so a configuration that only works for one kind of document does not win.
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
from sklearn.metrics import f1_score  # noqa: E402
from sklearn.model_selection import StratifiedGroupKFold  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.services.ai.neural_network import baseline, mlp  # noqa: E402
from app.services.ai.neural_network.attention import AttentionHead, TokenStore  # noqa: E402
from app.services.ai.neural_network.data import CLASSES, Split, is_real, load_splits  # noqa: E402
from app.services.ai.neural_network.metrics import summarize  # noqa: E402

SEEDS = (42, 43, 44)
N_FOLDS = 5
DOMAINS = ("academic", "administrative", "commerce", "legal")
INNER_SPLITS = 10  # one tenth of the real training part stops the training early
SYN_WEIGHTS = (0.0, 0.3, 1.0)
KINDS = {  # name prefix -> (kind, uses the lexical flags)
    "logreg": ("logreg", False), "logreg_lex": ("logreg", True),
    "mlp": ("mlp", False), "mlp_lex": ("mlp", True),
    "attn": ("attn", False), "attn_lex": ("attn", True),
}  # fmt: skip
CONFIGS = [
    {"name": f"{prefix}_syn{w}", "kind": kind, "lex": lex, "syn_weight": w, "balanced": True}
    for prefix, (kind, lex) in KINDS.items()
    for w in SYN_WEIGHTS
]


def macro_f1_present(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Macro F1 over the classes that actually occur in `y_true` (a held-out domain may lack some)."""
    return float(f1_score(y_true, y_pred, labels=sorted(set(y_true.tolist())), average="macro", zero_division=0))


def features(config: dict, split: Split) -> np.ndarray:
    return np.hstack([split.X, split.lex]) if config["lex"] else split.X


def inputs_for(config: dict, split: Split) -> tuple[torch.Tensor, ...]:
    if config["kind"] == "attn":
        return torch.from_numpy(split.token_rows), torch.from_numpy(split.lex)
    return (torch.from_numpy(features(config, split)),)


def new_model(config: dict, seed: int, split: Split) -> torch.nn.Module:
    torch.manual_seed(seed)
    if config["kind"] == "attn":
        return AttentionHead(TokenStore.get(), config["lex"])
    return mlp.build_mlp(features(config, split).shape[1])


def fit(config: dict, train: Split, seed: int, epochs: int | None = None):
    """Train `config` on `train` (real + synthetic). Returns (model, best_epoch).

    With `epochs` the inner early-stopping split is skipped and exactly that many epochs are run (final model)."""
    real = is_real(train.rows)
    weight = np.where(real, 1.0, config["syn_weight"]).astype(np.float32)
    train = train.take(weight > 0)
    weight = weight[weight > 0]
    if config["kind"] == "logreg":
        return baseline.train_logreg(
            features(config, train), train.y, weight, balanced=config["balanced"], seed=seed
        ), 0
    model = new_model(config, seed, train)
    if epochs is not None:
        result = mlp.fit_model(
            model, inputs_for(config, train), train.y, weight, balanced=config["balanced"], epochs=epochs, seed=seed
        )
        return result.model, epochs
    # inner early-stopping split: a group-aware tenth of the real training sentences
    real_idx = np.array([i for i, r in enumerate(train.rows) if r["label_source"] != "synthetic"])
    groups = np.array([train.rows[i].get("group", i) for i in real_idx])
    splitter = StratifiedGroupKFold(n_splits=INNER_SPLITS, shuffle=True, random_state=seed)
    _, val_pos = next(splitter.split(np.zeros(len(real_idx)), train.y[real_idx], groups))
    is_val = np.zeros(len(train), dtype=bool)
    is_val[real_idx[val_pos]] = True
    fit_part, val_part = train.take(~is_val), train.take(is_val)
    result = mlp.fit_model(
        model,
        inputs_for(config, fit_part),
        fit_part.y,
        weight[~is_val],
        balanced=config["balanced"],
        val_inputs=inputs_for(config, val_part),
        y_val=val_part.y,
        seed=seed,
    )
    return result.model, result.best_epoch


def proba(config: dict, model, split: Split) -> np.ndarray:
    if config["kind"] == "logreg":
        return baseline.predict_proba(model, features(config, split))
    return mlp.predict_proba(model, inputs_for(config, split))


def fit_predict(config: dict, train: Split, eval_split: Split, seed: int) -> tuple[np.ndarray, int]:
    model, epoch = fit(config, train, seed)
    return proba(config, model, eval_split), epoch


def run_config(config: dict, train: Split, seed: int) -> dict:
    real = is_real(train.rows)
    folds = np.array([r["fold"] if r["fold"] is not None else -1 for r in train.rows])
    domains = np.array([r["domain"] for r in train.rows])
    oof = np.zeros((len(train), len(CLASSES)), dtype=np.float32)
    epochs = []
    for f in range(N_FOLDS):
        held = real & (folds == f)
        probs, epoch = fit_predict(config, train.take(~held), train.take(held), seed)
        oof[held] = probs
        epochs.append(epoch)
    cv = summarize(train.y[real], oof[real].argmax(1))
    lodo = {}
    for d in DOMAINS:
        held = real & (domains == d)
        probs, _ = fit_predict(config, train.take(~held), train.take(held), seed)
        lodo[d] = {"macro_f1": macro_f1_present(train.y[held], probs.argmax(1)), "n": int(held.sum())}
    return {"cv": cv, "lodo": lodo, "epochs": epochs, "oof": oof[real].tolist() if seed == SEEDS[0] else None}


def summarize_config(config: dict, runs: list[dict]) -> dict:
    cv_f1 = [r["cv"]["macro_f1"] for r in runs]
    lodo_f1 = [np.mean([v["macro_f1"] for v in r["lodo"].values()]) for r in runs]
    per_class = lambda c, key: float(np.mean([r["cv"]["per_class"][c][key] for r in runs]))  # noqa: E731
    return {
        "config": config,
        "cv_macro_f1": [float(np.mean(cv_f1)), float(np.std(cv_f1))],
        "lodo_macro_f1": [float(np.mean(lodo_f1)), float(np.std(lodo_f1))],
        "score": float((np.mean(cv_f1) + np.mean(lodo_f1)) / 2),
        "recall": {c: per_class(c, "recall") for c in CLASSES},
        "f1": {c: per_class(c, "f1") for c in CLASSES},
        "lodo_by_domain": {d: float(np.mean([r["lodo"][d]["macro_f1"] for r in runs])) for d in DOMAINS},
        "epochs": [e for r in runs for e in r["epochs"]],
        "runs": runs,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["cv"])
    parser.add_argument("--only", default="", help="comma-separated name prefixes (e.g. attn,mlp_lex_syn1.0)")
    parser.add_argument("--tag", default="", help="suffix of the results file, to run several windows at once")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    torch.set_num_threads(4)
    train = load_splits()["train"]
    path = get_settings().reports_dir / "day3" / f"cv_results{args.tag}.json"
    path.parent.mkdir(exist_ok=True)
    results = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    wanted = [w for w in args.only.split(",") if w]
    started = time.time()
    for config in CONFIGS:
        if (wanted and not any(config["name"].startswith(w) for w in wanted)) or config["name"] in results:
            continue
        runs = []
        for seed in SEEDS[:1] if config["kind"] == "logreg" else SEEDS:  # logistic regression is deterministic
            runs.append(run_config(config, train, seed))
            lodo = np.mean([v["macro_f1"] for v in runs[-1]["lodo"].values()])
            print(
                f"{config['name']} seed {seed}: cv macro-F1 {runs[-1]['cv']['macro_f1']:.3f}  lodo {lodo:.3f}  "
                f"({time.time() - started:.0f} s)",
                flush=True,
            )
        runs = runs * (len(SEEDS) // len(runs))
        results[config["name"]] = summarize_config(config, runs)
        path.write_text(json.dumps(results), encoding="utf-8", newline="\n")  # saved after each configuration
    print("listo")
    return 0


if __name__ == "__main__":
    sys.exit(main())
