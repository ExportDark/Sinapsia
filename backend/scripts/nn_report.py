"""Day 3 report for the best configuration of `train_nn.py cv` (DECISIONS §3, §12).

Usage (from backend/):  python scripts/nn_report.py

Produces, in reports/: nn_report.md, nn_errors.md, nn_metrics.json and PNG plots (confusion matrix, learning
curve, filter threshold), and, in trained_models/: mlp_eval.pt (train only; the metrics come from it),
mlp_final.pt (train + both test sets, for the app) and baseline_logreg.joblib.
Test labels are Claude's until the human review is merged; rerun then.
"""

from __future__ import annotations

import json
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(BACKEND_DIR / "scripts"))
warnings.filterwarnings("ignore")

import joblib  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
import train_nn as tn  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.services.ai.neural_network.data import CLASSES, Split, is_real, load_splits  # noqa: E402
from app.services.ai.neural_network.metrics import summarize  # noqa: E402

OTHER = CLASSES.index("OTHER")
FRACTIONS = (0.25, 0.5, 0.75, 1.0)
CURVE_SEEDS = (42, 43)
LEAK_TARGET = 0.03  # share of non-OTHER real sentences we accept to call "confident OTHER"
THRESHOLDS = (0.5, 0.6, 0.7, 0.8, 0.9, 0.95)
N_ERRORS = 10


def concat(*splits: Split) -> Split:
    return Split(
        [r for s in splits for r in s.rows], np.vstack([s.X for s in splits]), np.concatenate([s.y for s in splits])
    )


def truncate(text: str, n: int = 230) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= n else flat[:n] + "…"


def learning_curve(config: dict, train: Split) -> dict:
    real = is_real(train.rows)
    folds = np.array([r["fold"] if r["fold"] is not None else -1 for r in train.rows])
    strata = np.array([f"{y}-{int(r)}" for y, r in zip(train.y, real, strict=True)])
    out = {}
    for fraction in FRACTIONS:
        scores = []
        for seed in CURVE_SEEDS:
            rng = np.random.default_rng(seed)
            oof = np.zeros((len(train), len(CLASSES)), dtype=np.float32)
            for f in range(tn.N_FOLDS):
                held = real & (folds == f)
                pool = np.where(~held)[0]
                chosen = []
                for stratum in np.unique(strata[pool]):
                    members = pool[strata[pool] == stratum]
                    take = max(1, round(len(members) * fraction))
                    chosen += rng.choice(members, take, replace=False).tolist()
                mask = np.zeros(len(train), dtype=bool)
                mask[chosen] = True
                oof[held] = tn.fit_predict(config, train.take(mask), train.X[held], seed)[0]
            scores.append(summarize(train.y[real], oof[real].argmax(1))["macro_f1"])
        out[fraction] = [float(np.mean(scores)), float(np.std(scores))]
        print(f"  curva {int(fraction * 100)} %: {out[fraction][0]:.3f}", flush=True)
    return out


def threshold_table(oof_real: np.ndarray, y_real: np.ndarray) -> list[dict]:
    """Sentence-level view of the fragment filter: who would be called 'confident OTHER' at each threshold."""
    p_other = oof_real[:, OTHER]
    confident = (oof_real.argmax(1) == OTHER) & (p_other >= 0)  # argmax is OTHER...
    rows = []
    for t in THRESHOLDS:
        sure = confident & (p_other >= t)
        non_other = y_real != OTHER
        rows.append(
            {
                "threshold": t,
                "confident_other_share": float(sure.mean()),  # upper bound of what the filter could skip
                "leak": float((sure & non_other).sum() / max(1, non_other.sum())),  # useful sentences called OTHER
                "other_precision": float((y_real[sure] == OTHER).mean()) if sure.any() else 1.0,
            }
        )
    return rows


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    torch.set_num_threads(4)
    settings, started = get_settings(), time.time()
    reports, models = settings.reports_dir, BACKEND_DIR / "trained_models"
    models.mkdir(exist_ok=True)
    results = json.loads((reports / "nn_cv.json").read_text(encoding="utf-8"))
    ranked = sorted(results.values(), key=lambda r: -r["score"])
    best = ranked[0]["config"]
    best_logreg = max((r for r in results.values() if r["config"]["kind"] == "logreg"), key=lambda r: r["score"])[
        "config"
    ]
    best_mlp = max((r for r in results.values() if r["config"]["kind"] == "mlp"), key=lambda r: r["score"])
    print(
        f"mejor configuración: {best['name']}; mejor MLP: {best_mlp['config']['name']}; baseline: {best_logreg['name']}"
    )
    config = best_mlp["config"]  # the report is about the neural network; the logistic baseline is compared next to it

    splits = load_splits()
    train, test_in, test_out = splits["train"], splits["test_in"], splits["test_out"]
    real = is_real(train.rows)
    real_rows = [r for r, k in zip(train.rows, real, strict=True) if k]
    y_real = train.y[real]
    oof = np.array(best_mlp["runs"][0]["oof"])  # seed 42, rows in the order of the real rows

    # ---- cross-validated metrics, recall and errors of the scarce classes
    cv = summarize(y_real, oof.argmax(1))
    per_domain = {}
    for d in tn.DOMAINS:
        m = np.array([r["domain"] == d for r in real_rows])
        per_domain[d] = {
            "n": int(m.sum()),
            **{k: v for k, v in summarize(y_real[m], oof[m].argmax(1)).items() if k != "confusion"},
        }
    errors = {}
    rng = np.random.default_rng(settings.seed)
    for c in ("EXCEPTION", "CONDITION"):
        ci = CLASSES.index(c)
        missed = np.where((y_real == ci) & (oof.argmax(1) != ci))[0]
        pick = rng.choice(missed, min(N_ERRORS, len(missed)), replace=False) if len(missed) else []
        errors[c] = {
            "support": int((y_real == ci).sum()),
            "missed": int(len(missed)),
            "recall": cv["per_class"][c]["recall"],
            "examples": [
                {
                    "doc": real_rows[i]["doc_id"],
                    "domain": real_rows[i]["domain"],
                    "source": real_rows[i]["label_source"],
                    "predicted": CLASSES[int(oof[i].argmax())],
                    "p_pred": float(oof[i].max()),
                    "p_true": float(oof[i][ci]),
                    "text": truncate(real_rows[i]["text"]),
                }
                for i in pick
            ],
        }

    # ---- in-domain vs out-of-domain (train only; 3 seeds)
    test_results = {}
    for name, split in (("test_in", test_in), ("test_out", test_out)):
        entry = {}
        for label, cfg in (("mlp", config), ("logreg", best_logreg)):
            runs = []
            for seed in tn.SEEDS:
                model, _ = tn.fit(cfg, train, seed)
                runs.append(summarize(split.y, tn.proba(cfg, model, split.X).argmax(1)))
            entry[label] = {
                "accuracy": [
                    float(np.mean([r["accuracy"] for r in runs])),
                    float(np.std([r["accuracy"] for r in runs])),
                ],
                "macro_f1_present": [
                    float(np.mean([r["macro_f1_present"] for r in runs])),
                    float(np.std([r["macro_f1_present"] for r in runs])),
                ],
                "seed42": runs[0],
            }
        test_results[name] = entry
        print(
            f"  {name}: mlp {entry['mlp']['macro_f1_present'][0]:.3f}  logreg {entry['logreg']['macro_f1_present'][0]:.3f}",
            flush=True,
        )

    # ---- learning curve and filter threshold
    curve = learning_curve(config, train)
    thresholds = threshold_table(oof, y_real)
    usable = [t for t in thresholds if t["leak"] <= LEAK_TARGET]
    chosen = min(usable, key=lambda t: t["threshold"]) if usable else thresholds[-1]
    print(f"umbral elegido: {chosen['threshold']}", flush=True)

    # ---- final models
    epochs = int(np.median(best_mlp["epochs"]))
    meta = {"config": config, "classes": CLASSES, "epochs": epochs, "threshold": chosen["threshold"], "trained_at": datetime.now().isoformat(timespec="seconds"), "e5": "intfloat/multilingual-e5-small"}  # fmt: skip
    eval_model, _ = tn.fit(config, train, settings.seed, epochs=epochs)
    torch.save({"state_dict": eval_model.state_dict(), "meta": {**meta, "trained_on": "train"}}, models / "mlp_eval.pt")
    final_model, _ = tn.fit(config, concat(train, test_in, test_out), settings.seed, epochs=epochs)
    torch.save({"state_dict": final_model.state_dict(), "meta": {**meta, "trained_on": "train+test_in+test_out"}}, models / "mlp_final.pt")  # fmt: skip
    lr_model, _ = tn.fit(best_logreg, train, settings.seed)
    joblib.dump(lr_model, models / "baseline_logreg.joblib")
    latency = []
    for _ in range(5):
        t0 = time.perf_counter()
        tn.proba(config, eval_model, train.X[:1000])
        latency.append((time.perf_counter() - t0) / 1000 * 1000)
    ms_per_sentence = float(np.median(latency))

    # ---- plots
    fig, ax = plt.subplots(figsize=(5.5, 4.8))
    cm = np.array(cv["confusion"], dtype=float)
    ax.imshow(cm / cm.sum(1, keepdims=True), cmap="Blues", vmin=0, vmax=1)
    for i in range(5):
        for j in range(5):
            ax.text(j, i, int(cm[i, j]), ha="center", va="center", fontsize=8)
    ax.set_xticks(range(5), CLASSES, rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(5), CLASSES, fontsize=8)
    ax.set_xlabel("predicha")
    ax.set_ylabel("real (Claude)")
    ax.set_title("Matriz de confusión (validación cruzada sin fuga)")
    fig.tight_layout()
    fig.savefig(reports / "nn_confusion.png", dpi=130)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(5.5, 3.8))
    xs = [int(f * 100) for f in FRACTIONS]
    ax.errorbar(xs, [curve[f][0] for f in FRACTIONS], yerr=[curve[f][1] for f in FRACTIONS], marker="o")
    ax.set(
        xlabel="% de los datos de entrenamiento",
        ylabel="F1 macro (CV, reales)",
        title="Curva de aprendizaje",
        xticks=xs,
    )
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(reports / "nn_learning_curve.png", dpi=130)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(5.5, 3.8))
    ax.plot([t["threshold"] for t in thresholds], [t["confident_other_share"] for t in thresholds], marker="o", label="oraciones OTHER seguras (ahorro máx.)")  # fmt: skip
    ax.plot([t["threshold"] for t in thresholds], [t["leak"] for t in thresholds], marker="s", label="oraciones útiles llamadas OTHER (fuga)")  # fmt: skip
    ax.axhline(LEAK_TARGET, color="grey", ls="--", lw=1)
    ax.set(xlabel="umbral de confianza en OTHER", title="Umbral del filtro")
    ax.legend(fontsize=7)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(reports / "nn_threshold.png", dpi=130)
    plt.close(fig)

    # ---- written report
    pc = cv["per_class"]
    md = ["# Reporte de la red neuronal (día 3)", "", f"Configuración: **{config['name']}** (MLP 384→256→128→5, dropout 0.3, Adam 1e-3, semilla {settings.seed}; sintéticos con peso {config['syn_weight']}; pesos por clase: {config['balanced']}). Baseline: **{best_logreg['name']}**.", ""]  # fmt: skip
    md += ["## Validación cruzada sin fuga (solo reales; semilla 42)", "", f"Accuracy {cv['accuracy']:.3f} · F1 macro {cv['macro_f1']:.3f} (media de 3 semillas: {best_mlp['cv_macro_f1'][0]:.3f} ± {best_mlp['cv_macro_f1'][1]:.3f}).", ""]  # fmt: skip
    md += ["| clase | precisión | recall | F1 | soporte |", "|---|---|---|---|---|"]
    md += [
        f"| {c} | {pc[c]['precision']:.2f} | {pc[c]['recall']:.2f} | {pc[c]['f1']:.2f} | {pc[c]['support']} |"
        for c in CLASSES
    ]
    md += ["", "![matriz](nn_confusion.png)", "", "## Recall de las clases escasas (reales)", ""]
    for c in ("EXCEPTION", "CONDITION"):
        md.append(f"- **{c}**: recall {errors[c]['recall']:.2f} ({errors[c]['support'] - errors[c]['missed']}/{errors[c]['support']} reales detectadas); errores en `nn_errors.md`.")  # fmt: skip
    md += ["", "## Por dominio (predicciones fuera de muestra)", "", "| dominio | n | accuracy | F1 macro (clases presentes) | recall EXCEPTION | recall CONDITION |", "|---|---|---|---|---|---|"]  # fmt: skip
    for d, v in per_domain.items():
        md.append(f"| {d} | {v['n']} | {v['accuracy']:.2f} | {v['macro_f1_present']:.2f} | {v['per_class']['EXCEPTION']['recall']:.2f} (n={v['per_class']['EXCEPTION']['support']}) | {v['per_class']['CONDITION']['recall']:.2f} (n={v['per_class']['CONDITION']['support']}) |")  # fmt: skip
    md += [
        "",
        "## Dominio excluido (LODO): entrenar sin un dominio y evaluar en él",
        "",
        "| dominio excluido | F1 macro |",
        "|---|---|",
    ]
    md += [f"| {d} | {best_mlp['lodo_by_domain'][d]:.3f} |" for d in tn.DOMAINS]
    md += ["", "## En dominio vs. fuera de dominio (entrenado solo con train; etiquetas de Claude, pendiente la revisión humana)", "", "| prueba | modelo | accuracy | F1 macro (clases presentes) |", "|---|---|---|---|"]  # fmt: skip
    for name, label in (
        ("test_in", "en dominio: TecNM cap. 12, 80"),
        ("test_out", "fuera de dominio: SAT Carta Porte, 100"),
    ):
        for m in ("mlp", "logreg"):
            e = test_results[name][m]
            md.append(f"| {label} | {m} | {e['accuracy'][0]:.3f} ± {e['accuracy'][1]:.3f} | {e['macro_f1_present'][0]:.3f} ± {e['macro_f1_present'][1]:.3f} |")  # fmt: skip
    md += ["", "## Curva de aprendizaje", "", "| datos de entrenamiento | F1 macro (CV) |", "|---|---|"]
    md += [f"| {int(f * 100)} % | {curve[f][0]:.3f} ± {curve[f][1]:.3f} |" for f in FRACTIONS]
    md += ["", "![curva](nn_learning_curve.png)", "", "## Umbral del filtro (sobre predicciones fuera de muestra)", "", "| umbral | oraciones OTHER seguras | útiles llamadas OTHER | precisión de OTHER |", "|---|---|---|---|"]  # fmt: skip
    md += [f"| {t['threshold']} | {100 * t['confident_other_share']:.1f} % | {100 * t['leak']:.1f} % | {100 * t['other_precision']:.1f} % |" for t in thresholds]  # fmt: skip
    md += ["", f"Umbral elegido: **{chosen['threshold']}** (el menor con fuga ≤ {100 * LEAK_TARGET:.0f} % de las oraciones útiles).", "", "![umbral](nn_threshold.png)", ""]  # fmt: skip
    md += [f"Latencia de inferencia del MLP: {ms_per_sentence:.3f} ms por oración (CPU, solo la red; sin embeber).", "", f"Modelos en `trained_models/`: `mlp_eval.pt` (solo train; de aquí salen las métricas), `mlp_final.pt` (train + pruebas, {epochs} épocas), `baseline_logreg.joblib`.", ""]  # fmt: skip
    (reports / "nn_report.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    me = [f"# Errores de las clases escasas (reales, fuera de muestra; {N_ERRORS} al azar con semilla fija)", ""]
    for c, e in errors.items():
        me += [f"## {c}: recall {e['recall']:.2f} — {e['missed']} de {e['support']} reales no detectadas", ""]
        for i, x in enumerate(e["examples"], 1):
            me.append(f"{i}. [{x['domain']} · {x['doc']} · {x['source']}] predicha **{x['predicted']}** (p={x['p_pred']:.2f}; p de la clase real={x['p_true']:.2f})  \n   {x['text']}")  # fmt: skip
        me.append("")
    (reports / "nn_errors.md").write_text("\n".join(me), encoding="utf-8", newline="\n")
    (reports / "nn_metrics.json").write_text(
        json.dumps(
            {
                "config": config,
                "cv": cv,
                "per_domain": per_domain,
                "tests": test_results,
                "curve": {str(k): v for k, v in curve.items()},
                "thresholds": thresholds,
                "chosen_threshold": chosen["threshold"],
                "epochs": epochs,
                "ms_per_sentence": ms_per_sentence,
                "errors": errors,
            }
        ),  # fmt: skip
        encoding="utf-8",
        newline="\n",
    )
    print(f"listo en {time.time() - started:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
