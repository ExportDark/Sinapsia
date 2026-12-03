"""Day 3: compare configurations with leakage-free cross-validation and leave-one-domain-out (DECISIONS §3, §12).

Usage (from backend/):
    python scripts/train_nn.py cv        # configurations x 3 seeds -> reports/nn_cv.json and reports/nn_cv.md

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
from app.services.ai.neural_network.data import CLASSES, Split, is_real, load_splits  # noqa: E402
from app.services.ai.neural_network.metrics import summarize  # noqa: E402

SEEDS = (42, 43, 44)
N_FOLDS = 5
DOMAINS = ("academic", "administrative", "commerce", "legal")
INNER_SPLITS = 8  # one eighth of the real training part stops the training early
CONFIGS = [
    {"name": f"mlp_syn{w}_{'bal' if bal else 'plain'}", "kind": "mlp", "syn_weight": w, "balanced": bal}
    for w in (0.0, 0.3, 1.0)
    for bal in (True, False)
] + [
    {"name": "logreg_syn0_bal", "kind": "logreg", "syn_weight": 0.0, "balanced": True},
    {"name": "logreg_syn1_bal", "kind": "logreg", "syn_weight": 1.0, "balanced": True},
]  # fmt: skip


def macro_f1_present(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Macro F1 over the classes that actually occur in `y_true` (a held-out domain may lack some)."""
    return float(f1_score(y_true, y_pred, labels=sorted(set(y_true.tolist())), average="macro", zero_division=0))


def fit(config: dict, train: Split, seed: int, epochs: int | None = None):
    """Train `config` on `train` (real + synthetic). Returns (model, best_epoch).

    With `epochs` the inner early-stopping split is skipped and exactly that many epochs are run (final model)."""
    real = is_real(train.rows)
    weight = np.where(real, 1.0, config["syn_weight"]).astype(np.float32)
    keep = weight > 0
    X, y, w = train.X[keep], train.y[keep], weight[keep]
    rows = [r for r, k in zip(train.rows, keep, strict=True) if k]
    if config["kind"] == "logreg":
        return baseline.train_logreg(X, y, w, balanced=config["balanced"], seed=seed), 0
    if epochs is not None:
        result = mlp.train_mlp(X, y, w, balanced=config["balanced"], epochs=epochs, seed=seed)
        return result.model, epochs
    # inner early-stopping split: a group-aware eighth of the real training sentences
    real_idx = np.array([i for i, r in enumerate(rows) if r["label_source"] != "synthetic"])
    groups = np.array([rows[i].get("group", i) for i in real_idx])
    splitter = StratifiedGroupKFold(n_splits=INNER_SPLITS, shuffle=True, random_state=seed)
    _, val_pos = next(splitter.split(np.zeros(len(real_idx)), y[real_idx], groups))
    val_idx = real_idx[val_pos]
    fit_mask = np.ones(len(X), dtype=bool)
    fit_mask[val_idx] = False
    result = mlp.train_mlp(
        X[fit_mask],
        y[fit_mask],
        w[fit_mask],
        balanced=config["balanced"],
        X_val=X[val_idx],
        y_val=y[val_idx],
        seed=seed,
    )
    return result.model, result.best_epoch


def proba(config: dict, model, X: np.ndarray) -> np.ndarray:
    return baseline.predict_proba(model, X) if config["kind"] == "logreg" else mlp.predict_proba(model, X)


def fit_predict(config: dict, train: Split, eval_X: np.ndarray, seed: int) -> tuple[np.ndarray, int]:
    model, epoch = fit(config, train, seed)
    return proba(config, model, eval_X), epoch


def run_config(config: dict, train: Split, seed: int) -> dict:
    real = is_real(train.rows)
    folds = np.array([r["fold"] if r["fold"] is not None else -1 for r in train.rows])
    domains = np.array([r["domain"] for r in train.rows])
    oof = np.zeros((len(train), len(CLASSES)), dtype=np.float32)
    epochs = []
    for f in range(N_FOLDS):
        held = real & (folds == f)
        proba, epoch = fit_predict(config, train.take(~held), train.X[held], seed)
        oof[held] = proba
        epochs.append(epoch)
    cv = summarize(train.y[real], oof[real].argmax(1))
    lodo = {}
    for d in DOMAINS:
        held = real & (domains == d)
        proba, _ = fit_predict(config, train.take(~held), train.X[held], seed)
        lodo[d] = {"macro_f1": macro_f1_present(train.y[held], proba.argmax(1)), "n": int(held.sum())}
    return {"cv": cv, "lodo": lodo, "epochs": epochs, "oof": oof[real].tolist() if seed == SEEDS[0] else None}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["cv"])
    parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    torch.set_num_threads(4)
    train = load_splits()["train"]
    results = {}
    started = time.time()
    for config in CONFIGS:
        runs = []
        for seed in SEEDS:
            runs.append(run_config(config, train, seed))
            print(f"{config['name']} seed {seed}: cv macro-F1 {runs[-1]['cv']['macro_f1']:.3f}  "
                  f"lodo {np.mean([v['macro_f1'] for v in runs[-1]['lodo'].values()]):.3f}  "
                  f"({time.time() - started:.0f} s)", flush=True)  # fmt: skip
        cv_f1 = [r["cv"]["macro_f1"] for r in runs]
        lodo_f1 = [np.mean([v["macro_f1"] for v in r["lodo"].values()]) for r in runs]
        results[config["name"]] = {
            "config": config,
            "cv_macro_f1": [float(np.mean(cv_f1)), float(np.std(cv_f1))],
            "lodo_macro_f1": [float(np.mean(lodo_f1)), float(np.std(lodo_f1))],
            "score": float((np.mean(cv_f1) + np.mean(lodo_f1)) / 2),
            "recall": {
                c: float(np.mean([r["cv"]["per_class"][c]["recall"] for r in runs])) for c in ("EXCEPTION", "CONDITION")
            },
            "lodo_by_domain": {d: float(np.mean([r["lodo"][d]["macro_f1"] for r in runs])) for d in DOMAINS},
            "epochs": [e for r in runs for e in r["epochs"]],
            "runs": runs,
        }
    out = get_settings().reports_dir
    (out / "nn_cv.json").write_text(json.dumps(results), encoding="utf-8", newline="\n")
    ranked = sorted(results.values(), key=lambda r: -r["score"])
    md = ["# Comparación de configuraciones (validación cruzada sin fuga + dominio excluido)", ""]
    md += [
        "Evaluación solo con oraciones reales. `CV` = 5 pliegues sin fuga; `LODO` = entrenar sin un dominio real y evaluar en él "
        "(media de los 4 dominios). Puntaje = promedio de ambos. Media ± desviación de 3 semillas.",
        "",
        "| configuración | F1 macro CV | F1 macro LODO | puntaje | recall EXCEPTION | recall CONDITION |",
        "|---|---|---|---|---|---|",
    ]
    for r in ranked:
        md.append(
            f"| {r['config']['name']} | {r['cv_macro_f1'][0]:.3f} ± {r['cv_macro_f1'][1]:.3f} | "
            f"{r['lodo_macro_f1'][0]:.3f} ± {r['lodo_macro_f1'][1]:.3f} | {r['score']:.3f} | "
            f"{r['recall']['EXCEPTION']:.2f} | {r['recall']['CONDITION']:.2f} |"
        )
    md += [
        "",
        "## F1 macro por dominio excluido (LODO)",
        "",
        "| configuración | " + " | ".join(DOMAINS) + " |",
        "|---|" + "---|" * len(DOMAINS),
    ]
    for r in ranked:
        md.append(f"| {r['config']['name']} | " + " | ".join(f"{r['lodo_by_domain'][d]:.3f}" for d in DOMAINS) + " |")
    md += ["", f"Mejor configuración: **{ranked[0]['config']['name']}**.", ""]
    (out / "nn_cv.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
