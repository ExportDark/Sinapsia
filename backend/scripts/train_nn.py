"""Day 3: search the network head with leakage-free cross-validation and leave-one-domain-out (DECISIONS §3, §12).

Usage (from backend/):
    python scripts/train_nn.py cv [--only widedeep,mlpreg] [--tag _a]   # configurations x 3 seeds -> reports/day3/cv_results_ext*.json
    python scripts/train_nn.py select                                    # ranking, winner, seed ensemble -> reports/day3/selection_ext.json
Day 7 round: add `--round day7 --encoder intfloat/multilingual-e5-large` to both commands (own reports folder and
out-of-fold folder; `select` then ranks only the configurations that were run).
Heads (all over the 384 e5 values + the 17 lexical flags): logistic regression (baseline only), the first-round
MLP, a regularized MLP (weight decay, label smoothing) and Wide & Deep, each with synthetic sentences weighted
0, 0.3 and 1. Finished configurations are skipped (resumable). The out-of-fold probabilities of every seed go to
storage/oof/<config>.npz: the seed ensemble is built from them.

Evaluation always uses REAL sentences only (synthetic ones are added to the training part of each split).
Early stopping uses an inner, group-aware split of the real training sentences, never the held-out fold.
Selection score = mean of the cross-validation macro F1 and the leave-one-domain-out macro F1 over all domains
(so a configuration that only works for one kind of document does not win). The mean over the four original
domains is also reported, to compare with the first round (0.637).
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
from app.services.ai.embeddings.e5 import MODEL_NAME  # noqa: E402
from app.services.ai.neural_network import baseline, mlp  # noqa: E402
from app.services.ai.neural_network.classifier import build_head  # noqa: E402
from app.services.ai.neural_network.data import CLASSES, Split, is_real, load_splits  # noqa: E402
from app.services.ai.neural_network.metrics import summarize  # noqa: E402

SEEDS = (42, 43, 44)
N_FOLDS = 5
ORIGINAL_DOMAINS = ("academic", "administrative", "commerce", "legal")  # the first round (0.637 leave-one-domain-out)
INNER_SPLITS = 10  # one tenth of the real training part stops the training early
SYN_WEIGHTS = (0.0, 0.3, 1.0)
TIE = 0.01  # scores closer than this are a tie: the lower synthetic weight wins
ROUND = "day3"  # reports/<round>/ and storage/oof[_<round>]/; set by `configure`
ENCODER = MODEL_NAME  # the sentence encoder of the round (its embeddings: data.encoder_dir)
OOF_DIR = BACKEND_DIR / "storage" / "oof"
SELECTION = "selection_ext.json"


def configure(round_name: str = "day3", encoder: str = MODEL_NAME) -> None:
    """Point the module at a round: day 3 keeps the original files, any other round gets its own."""
    global ROUND, ENCODER, OOF_DIR, SELECTION
    ROUND, ENCODER = round_name, encoder
    OOF_DIR = BACKEND_DIR / "storage" / ("oof" if round_name == "day3" else f"oof_{round_name}")
    SELECTION = "selection_ext.json" if round_name == "day3" else "selection.json"


def round_dir() -> Path:
    return get_settings().reports_dir / ROUND


def architectures() -> list[dict]:
    specs = [{"arch": "logreg_lex", "kind": "logreg"}, {"arch": "mlp_lex", "kind": "mlp"}]
    specs.append({"arch": "mlp_lex_std", "kind": "mlp", "scale": True})  # day 8: standardized input
    for wd in ("1e-4", "1e-3"):
        specs.append({"arch": f"mlpreg_wd{wd}", "kind": "mlpreg", "hidden": 64, "dropout": 0.3,
                      "weight_decay": float(wd), "label_smoothing": 0.1})  # fmt: skip
    for hidden in (64, 128):
        for dropout in (0.3, 0.5):
            specs.append({"arch": f"widedeep_h{hidden}_d{dropout}", "kind": "widedeep", "hidden": hidden, "dropout": dropout})  # fmt: skip
    return specs


CONFIGS = [
    {**spec, "name": f"{spec['arch']}_syn{w}", "syn_weight": w, "balanced": True}
    for spec in architectures()
    for w in SYN_WEIGHTS
]


def macro_f1_present(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Macro F1 over the classes that actually occur in `y_true` (a held-out domain may lack some)."""
    return float(f1_score(y_true, y_pred, labels=sorted(set(y_true.tolist())), average="macro", zero_division=0))


def features(split: Split, scaler: tuple[np.ndarray, np.ndarray] | None = None) -> np.ndarray:
    """e5 values + lexical flags; with `scaler` (mean, std fitted on the training part only) standardized."""
    x = np.hstack([split.X, split.lex])
    return x if scaler is None else ((x - scaler[0]) / scaler[1]).astype(np.float32)


def fit_scaler(train: Split) -> tuple[np.ndarray, np.ndarray]:
    x = np.hstack([train.X, train.lex])
    return x.mean(axis=0), np.maximum(x.std(axis=0), 1e-6)


def new_model(config: dict, seed: int, in_dim: int) -> torch.nn.Module:
    torch.manual_seed(seed)
    return build_head(config, in_dim)


def fit_kwargs(config: dict) -> dict:
    return {"weight_decay": config.get("weight_decay", 0.0), "label_smoothing": config.get("label_smoothing", 0.0)}


def fit(config: dict, train: Split, seed: int, epochs: int | None = None):
    """Train `config` on `train` (real + synthetic). Returns (model, best_epoch).

    With `epochs` the inner early-stopping split is skipped and exactly that many epochs are run (final model)."""
    real = is_real(train.rows)
    weight = np.where(real, 1.0, config["syn_weight"]).astype(np.float32)
    train = train.take(weight > 0)
    weight = weight[weight > 0]
    if config["kind"] == "logreg":
        return baseline.train_logreg(features(train), train.y, weight, balanced=config["balanced"], seed=seed), 0
    scaler = fit_scaler(train) if config.get("scale") else None  # never sees the held-out fold
    model = new_model(config, seed, features(train).shape[1])
    kwargs = fit_kwargs(config)
    if epochs is not None:
        result = mlp.fit_model(
            model, (torch.from_numpy(features(train, scaler)),), train.y, weight,
            balanced=config["balanced"], epochs=epochs, seed=seed, **kwargs,
        )  # fmt: skip
        result.model.scaler = scaler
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
        (torch.from_numpy(features(fit_part, scaler)),),
        fit_part.y,
        weight[~is_val],
        balanced=config["balanced"],
        val_inputs=(torch.from_numpy(features(val_part, scaler)),),
        y_val=val_part.y,
        seed=seed,
        **kwargs,
    )
    result.model.scaler = scaler
    return result.model, result.best_epoch


def proba(config: dict, model, split: Split) -> np.ndarray:
    if config["kind"] == "logreg":
        return baseline.predict_proba(model, features(split))
    return mlp.predict_proba(model, (torch.from_numpy(features(split, getattr(model, "scaler", None))),))


def fit_predict(config: dict, train: Split, eval_split: Split, seed: int) -> tuple[np.ndarray, int]:
    model, epoch = fit(config, train, seed)
    return proba(config, model, eval_split), epoch


def domains_of(train: Split) -> list[str]:
    return sorted({r["domain"] for r, real in zip(train.rows, is_real(train.rows), strict=True) if real})


def run_config(config: dict, train: Split, seed: int) -> dict:
    real = is_real(train.rows)
    folds = np.array([r["fold"] if r["fold"] is not None else -1 for r in train.rows])
    domains = np.array([r["domain"] for r in train.rows])
    cv_oof = np.zeros((len(train), len(CLASSES)), dtype=np.float32)
    lodo_oof = np.zeros_like(cv_oof)
    epochs = []
    for f in range(N_FOLDS):
        held = real & (folds == f)
        probs, epoch = fit_predict(config, train.take(~held), train.take(held), seed)
        cv_oof[held] = probs
        epochs.append(epoch)
    lodo = {}
    for d in domains_of(train):
        held = real & (domains == d)
        probs, _ = fit_predict(config, train.take(~held), train.take(held), seed)
        lodo_oof[held] = probs
        lodo[d] = {"macro_f1": macro_f1_present(train.y[held], probs.argmax(1)), "n": int(held.sum())}
    return {
        "cv": summarize(train.y[real], cv_oof[real].argmax(1)),
        "lodo": lodo,
        "epochs": epochs,
        "cv_oof": cv_oof[real],
        "lodo_oof": lodo_oof[real],
    }


def mean_lodo(lodo: dict[str, dict], only: tuple[str, ...] | None = None) -> float:
    return float(np.mean([v["macro_f1"] for d, v in lodo.items() if only is None or d in only]))


def summarize_config(config: dict, runs: list[dict]) -> dict:
    cv_f1 = [r["cv"]["macro_f1"] for r in runs]
    lodo_all = [mean_lodo(r["lodo"]) for r in runs]
    lodo_orig = [mean_lodo(r["lodo"], ORIGINAL_DOMAINS) for r in runs]
    per_class = lambda c, key: float(np.mean([r["cv"]["per_class"][c][key] for r in runs]))  # noqa: E731
    return {
        "config": config,
        "cv_macro_f1": [float(np.mean(cv_f1)), float(np.std(cv_f1))],
        "lodo_macro_f1": [float(np.mean(lodo_all)), float(np.std(lodo_all))],
        "lodo4_macro_f1": [float(np.mean(lodo_orig)), float(np.std(lodo_orig))],
        "score": float((np.mean(cv_f1) + np.mean(lodo_all)) / 2),
        "recall": {c: per_class(c, "recall") for c in CLASSES},
        "f1": {c: per_class(c, "f1") for c in CLASSES},
        "lodo_by_domain": {d: float(np.mean([r["lodo"][d]["macro_f1"] for r in runs])) for d in runs[0]["lodo"]},
        "epochs": [e for r in runs for e in r["epochs"]],
    }


def cmd_cv(args: argparse.Namespace) -> int:
    torch.set_num_threads(4)
    train = load_splits(ENCODER)["train"]
    path = round_dir() / f"cv_results_ext{args.tag}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    OOF_DIR.mkdir(parents=True, exist_ok=True)
    results = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    wanted = [w for w in args.only.split(",") if w]
    started = time.time()
    for config in CONFIGS:
        if (wanted and not any(config["name"].startswith(w) for w in wanted)) or config["name"] in results:
            continue
        runs = []
        seeds = SEEDS[:1] if config["kind"] == "logreg" else SEEDS  # logistic regression is deterministic
        for seed in seeds:
            runs.append(run_config(config, train, seed))
            print(
                f"{config['name']} seed {seed}: cv macro-F1 {runs[-1]['cv']['macro_f1']:.3f}  "
                f"lodo {mean_lodo(runs[-1]['lodo']):.3f}  lodo4 {mean_lodo(runs[-1]['lodo'], ORIGINAL_DOMAINS):.3f}  "
                f"({time.time() - started:.0f} s)",
                flush=True,
            )
        arrays = {
            f"{kind}_{seed}": r[f"{kind}_oof"] for seed, r in zip(seeds, runs, strict=True) for kind in ("cv", "lodo")
        }
        np.savez(OOF_DIR / f"{config['name']}.npz", **arrays)
        results[config["name"]] = summarize_config(config, runs)
        path.write_text(json.dumps(results), encoding="utf-8", newline="\n")  # saved after each configuration
    print("listo")
    return 0


# ---------------------------------------------------------------------------- selection and seed ensemble


def load_results() -> dict[str, dict]:
    merged: dict[str, dict] = {}
    for path in sorted(round_dir().glob("cv_results_ext*.json")):
        merged.update(json.loads(path.read_text(encoding="utf-8")))
    return merged


def pick_weight(rows: dict[float, dict]) -> float:
    """Synthetic weight of one architecture: the lowest weight whose score is within `TIE` of the best."""
    best = max(r["score"] for r in rows.values())
    return min(w for w, r in rows.items() if r["score"] >= best - TIE)


def ensemble_metrics(name: str, train: Split) -> dict:
    """The seeds' out-of-fold probabilities averaged: the numbers of the final model."""
    real = is_real(train.rows)
    y = train.y[real]
    domains = np.array([r["domain"] for r, keep in zip(train.rows, real, strict=True) if keep])
    z = np.load(OOF_DIR / f"{name}.npz")
    seeds = sorted({int(k.split("_")[1]) for k in z.files})
    cv = np.mean([z[f"cv_{s}"] for s in seeds], axis=0)
    lodo_probs = np.mean([z[f"lodo_{s}"] for s in seeds], axis=0)
    lodo = {
        d: {"macro_f1": macro_f1_present(y[domains == d], lodo_probs[domains == d].argmax(1)), "n": int((domains == d).sum())}
        for d in sorted(set(domains.tolist()))
    }  # fmt: skip
    cv_summary = summarize(y, cv.argmax(1))
    return {
        "seeds": seeds,
        "cv": cv_summary,
        "lodo": lodo,
        "lodo_macro_f1": mean_lodo(lodo),
        "lodo4_macro_f1": mean_lodo(lodo, ORIGINAL_DOMAINS),
        "score": (cv_summary["macro_f1"] + mean_lodo(lodo)) / 2,
    }


def cmd_select(_: argparse.Namespace) -> int:
    results = load_results()
    missing = [c["name"] for c in CONFIGS if c["name"] not in results]
    if ROUND == "day3" and missing:  # other rounds run a chosen subset of the configurations
        print(f"faltan {len(missing)} configuraciones: {', '.join(missing[:6])}...")
        return 1
    by_arch: dict[str, dict[float, dict]] = {}
    for r in results.values():
        by_arch.setdefault(r["config"]["arch"], {})[r["config"]["syn_weight"]] = r
    chosen = {arch: (pick_weight(rows), rows) for arch, rows in by_arch.items()}
    network_archs = [a for a in chosen if a != "logreg_lex"]
    winner = max(network_archs, key=lambda a: max(r["score"] for r in chosen[a][1].values()))
    weight = chosen[winner][0]
    baseline_weight = chosen["logreg_lex"][0]
    win, base = chosen[winner][1][weight], chosen["logreg_lex"][1][baseline_weight]
    train = load_splits(ENCODER)["train"]
    name = win["config"]["name"]
    ensemble = ensemble_metrics(name, train)
    out = {
        "round": ROUND,
        "encoder": ENCODER,
        "winner": name,
        "winner_config": win["config"],
        "weights": {a: w for a, (w, _) in chosen.items()},
        "baseline": base["config"]["name"],
        "difference_vs_baseline": win["score"] - base["score"],
        "network_more_than_002_below_baseline": bool(base["score"] - win["score"] > 0.02),
        "median_best_epoch": float(np.median(win["epochs"])),
        "single_seed": {k: win[k] for k in ("cv_macro_f1", "lodo_macro_f1", "lodo4_macro_f1", "score", "recall", "lodo_by_domain")},
        "baseline_metrics": {k: base[k] for k in ("cv_macro_f1", "lodo_macro_f1", "lodo4_macro_f1", "score", "recall", "lodo_by_domain")},
        "ensemble": ensemble,
        "table": [
            {"name": r["config"]["name"], "arch": r["config"]["arch"], "syn_weight": r["config"]["syn_weight"],
             "cv": r["cv_macro_f1"][0], "lodo": r["lodo_macro_f1"][0], "lodo4": r["lodo4_macro_f1"][0],
             "score": r["score"], "recall_condition": r["recall"]["CONDITION"], "chosen_weight": r["config"]["syn_weight"] == chosen[r["config"]["arch"]][0]}
            for r in sorted(results.values(), key=lambda r: -r["score"])
        ],
    }  # fmt: skip
    (round_dir() / SELECTION).write_text(json.dumps(out, indent=1), encoding="utf-8", newline="\n")
    print(f"ganador: {name} (puntaje {win['score']:.3f}; LR+banderas {base['score']:.3f} con peso {baseline_weight})")
    print(f"ensamble de {len(ensemble['seeds'])} semillas: cv {ensemble['cv']['macro_f1']:.3f}  lodo5 {ensemble['lodo_macro_f1']:.3f}  "
          f"lodo4 {ensemble['lodo4_macro_f1']:.3f}  recall CONDITION {ensemble['cv']['per_class']['CONDITION']['recall']:.3f}")  # fmt: skip
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="stage", required=True)
    cv = sub.add_parser("cv")
    cv.add_argument("--only", default="", help="comma-separated name prefixes (e.g. widedeep,mlpreg_wd1e-4_syn0.3)")
    cv.add_argument("--tag", default="", help="suffix of the results file, to run several windows at once")
    cv.set_defaults(func=cmd_cv)
    sub.add_parser("select").set_defaults(func=cmd_select)
    for p in sub.choices.values():
        p.add_argument("--round", default="day3", help="day3 (original files) or another name for a new round")
        p.add_argument("--encoder", default=MODEL_NAME, help="sentence encoder of the round")
    args = parser.parse_args()
    configure(args.round, args.encoder)
    sys.stdout.reconfigure(encoding="utf-8")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
