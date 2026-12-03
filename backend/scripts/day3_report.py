"""Day 3, second round: lexical flags and attention head (DECISIONS §3, §12). Report of `train_nn.py cv`.

Usage (from backend/):  python scripts/day3_report.py
Reads reports/day3/cv_results*.json and writes reports/day3/lexical_attention.md (+ JSON and PNG plots):
the comparison table (with the real-vs-synthetic AUC), 10 EXCEPTION and 10 CONDITION examples with the three
words the attention head looked at most, the filter threshold curve and the CPU time per sentence of the best
configuration. It does NOT write a final model: nothing in trained_models/ or the pipeline changes.
"""

from __future__ import annotations

import json
import sys
import time
import warnings
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(BACKEND_DIR / "scripts"))
warnings.filterwarnings("ignore")

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
import train_nn as tn  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402
from sklearn.model_selection import StratifiedGroupKFold  # noqa: E402
from sklearn.pipeline import make_pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.services.ai.embeddings.e5 import E5Embedder  # noqa: E402
from app.services.ai.neural_network.attention import TokenStore  # noqa: E402
from app.services.ai.neural_network.data import CLASSES, Split, is_real, load_splits  # noqa: E402
from app.services.ai.neural_network.lexical import lexical_features  # noqa: E402
from app.services.ai.neural_network.metrics import summarize  # noqa: E402

OTHER = CLASSES.index("OTHER")
THRESHOLDS = (0.5, 0.6, 0.7, 0.8, 0.9, 0.95)
LEAK_TARGET = 0.03
N_EXAMPLES = 10
SKIP_PREFIX = 2  # "▁passage" and ":" after <s>


def truncate(text: str, n: int = 200) -> str:
    flat = " ".join(text.split())
    return (flat if len(flat) <= n else flat[:n] + "…").replace("|", "\\|")


def load_results(directory: Path) -> dict:
    results = {}
    for path in sorted(directory.glob("cv_results*.json")):
        results.update(json.loads(path.read_text(encoding="utf-8")))
    return results


def top_words(weights: np.ndarray, ids: np.ndarray, mask: np.ndarray, tokenizer, k: int = 3) -> list[tuple[str, float]]:
    """The k words (sentencepiece pieces joined) with the most attention; special tokens and the prefix are skipped."""
    pieces = tokenizer.convert_ids_to_tokens([int(i) for i in ids[mask]])
    words: list[list] = []  # [text, weight]
    seen = 0
    for piece, w in zip(pieces, weights[: len(pieces)], strict=False):
        if piece in tokenizer.all_special_tokens:
            continue
        seen += 1
        if seen <= SKIP_PREFIX:
            continue
        if piece.startswith("▁") or not words:
            words.append([piece.lstrip("▁"), float(w)])
        else:
            words[-1][0] += piece
            words[-1][1] += float(w)
    words = [w for w in words if w[0].strip('▁.,;:()"“”') != ""]
    words.sort(key=lambda x: -x[1])
    return [(w[0], w[1]) for w in words[:k]]


def attention_cv(config: dict, train: Split, seed: int) -> tuple[np.ndarray, dict[int, list]]:
    """Out-of-fold probabilities of an attention config and the top words of each held-out real sentence."""
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained("intfloat/multilingual-e5-small")
    store = TokenStore.get()
    real = is_real(train.rows)
    folds = np.array([r["fold"] if r["fold"] is not None else -1 for r in train.rows])
    oof = np.zeros((len(train), len(CLASSES)), dtype=np.float32)
    words: dict[int, list] = {}
    for f in range(tn.N_FOLDS):
        held = real & (folds == f)
        model, _ = tn.fit(config, train.take(~held), seed)
        held_split = train.take(held)
        oof[held] = tn.proba(config, model, held_split)
        model.eval()
        with torch.no_grad():
            _, weights = model.attend(torch.from_numpy(held_split.token_rows))
        for pos, (i, row) in enumerate(zip(np.where(held)[0], held_split.token_rows, strict=True)):
            words[int(i)] = top_words(weights[pos].numpy(), store.ids[row], store.mask[row].numpy(), tokenizer)
    return oof, words


def real_vs_synthetic_auc(features: np.ndarray, rows: list[dict], y: np.ndarray, seed: int) -> dict:
    """Out-of-fold AUC of a classifier that tells real from synthetic sentences (1 = synthetic) on `features`."""
    synthetic = np.array([r["label_source"] == "synthetic" for r in rows])
    groups = np.array([r["group"] if r.get("group") is not None else 100_000 + i for i, r in enumerate(rows)])
    splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    strata = np.array([f"{c}-{int(s)}" for c, s in zip(y, synthetic, strict=True)])
    score = np.zeros(len(rows))
    for train_idx, test_idx in splitter.split(features, strata, groups):
        clf = make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=300))
        clf.fit(features[train_idx], synthetic[train_idx])
        score[test_idx] = clf.predict_proba(features[test_idx])[:, 1]
    out = {"all": float(roc_auc_score(synthetic, score))}
    for c in ("EXCEPTION", "CONDITION"):
        m = y == CLASSES.index(c)
        out[c] = float(roc_auc_score(synthetic[m], score[m]))
    return out


def threshold_table(oof_real: np.ndarray, y_real: np.ndarray) -> list[dict]:
    """Sentence-level view of the fragment filter: who would be called 'confident OTHER' at each threshold."""
    p_other = oof_real[:, OTHER]
    argmax_other = oof_real.argmax(1) == OTHER
    non_other = y_real != OTHER
    rows = []
    for t in THRESHOLDS:
        sure = argmax_other & (p_other >= t)
        rows.append(
            {
                "threshold": t,
                "saving": float(sure.mean()),
                "leak": float((sure & non_other).sum() / max(1, non_other.sum())),
                "other_precision": float((y_real[sure] == OTHER).mean()) if sure.any() else 1.0,
            }
        )
    return rows


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    torch.set_num_threads(4)
    settings, started = get_settings(), time.time()
    out_dir = settings.reports_dir / "day3"
    results = load_results(out_dir)
    ranked = sorted(results.values(), key=lambda r: -r["score"])
    best = ranked[0]
    best_attn = max((r for r in results.values() if r["config"]["kind"] == "attn"), key=lambda r: r["score"])
    print(f"mejor: {best['config']['name']}  mejor atención: {best_attn['config']['name']}", flush=True)

    train = load_splits()["train"]
    real = is_real(train.rows)
    y_real = train.y[real]
    real_rows = [r for r, k in zip(train.rows, real, strict=True) if k]

    # ---- real vs synthetic AUC for every input representation
    syn_config = {"name": "attn_syn1.0", "kind": "attn", "lex": False, "syn_weight": 1.0, "balanced": True}
    head, _ = tn.fit(syn_config, train, settings.seed)
    head.eval()
    with torch.no_grad():
        pooled = head.attend(torch.from_numpy(train.token_rows))[0].numpy()
    representations = {
        "e5 (promedio)": train.X,
        "e5 + banderas": np.hstack([train.X, train.lex]),
        "atención (vector agrupado)": pooled,
        "atención + banderas": np.hstack([pooled, train.lex]),
    }
    auc = {
        name: real_vs_synthetic_auc(feat, train.rows, train.y, settings.seed) for name, feat in representations.items()
    }
    family_auc = {"logreg": "e5 (promedio)", "mlp": "e5 (promedio)", "logreg_lex": "e5 + banderas", "mlp_lex": "e5 + banderas", "attn": "atención (vector agrupado)", "attn_lex": "atención + banderas"}  # fmt: skip
    print("AUC real vs sintético:", {k: round(v["all"], 3) for k, v in auc.items()}, flush=True)

    def family(config: dict) -> str:
        return config["name"].rsplit("_syn", 1)[0]

    # ---- attention examples (best attention configuration, out of fold)
    oof_attn, words = attention_cv(best_attn["config"], train, settings.seed)
    oof_best = np.array(best["runs"][0]["oof"])  # rows in the order of the real sentences, seed 42
    real_idx = np.where(real)[0]
    rng = np.random.default_rng(settings.seed)
    examples = {}
    for c in ("EXCEPTION", "CONDITION"):
        ci = CLASSES.index(c)
        pool = np.where(y_real == ci)[0]
        pick = rng.choice(pool, N_EXAMPLES, replace=False)
        examples[c] = [
            {
                "doc": real_rows[p]["doc_id"],
                "domain": real_rows[p]["domain"],
                "pred_best": CLASSES[int(oof_best[p].argmax())],
                "pred_attn": CLASSES[int(oof_attn[real_idx[p]].argmax())],
                "words": words[int(real_idx[p])],
                "text": truncate(real_rows[p]["text"]),
            }
            for p in pick
        ]
    attn_cv = summarize(y_real, oof_attn[real].argmax(1))

    # ---- filter threshold curve of the best configuration
    thresholds = threshold_table(oof_best, y_real)
    usable = [t for t in thresholds if t["leak"] <= LEAK_TARGET]
    chosen = min(usable, key=lambda t: t["threshold"]) if usable else thresholds[-1]
    fig, ax = plt.subplots(figsize=(5.5, 3.8))
    ax.plot([t["threshold"] for t in thresholds], [100 * t["saving"] for t in thresholds], marker="o", label="oraciones OTHER seguras (ahorro máx.)")  # fmt: skip
    ax.plot([t["threshold"] for t in thresholds], [100 * t["leak"] for t in thresholds], marker="s", label="oraciones útiles llamadas OTHER (fuga)")  # fmt: skip
    ax.axhline(100 * LEAK_TARGET, color="grey", ls="--", lw=1)
    ax.set(
        xlabel="umbral de confianza en OTHER",
        ylabel="% de las oraciones",
        title=f"Umbral del filtro: {best['config']['name']}",
    )
    ax.legend(fontsize=7)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_dir / "threshold.png", dpi=130)
    plt.close(fig)

    # ---- CPU time per sentence of the best configuration (weights do not change the cost of a forward pass)
    sample = [r["text"] for r in real_rows[:100]]
    embedder = E5Embedder()
    _ = embedder.model
    embedder.embed(sample[:4])
    t0 = time.perf_counter()
    for text in sample:
        embedder.embed([text])
    e5_ms = (time.perf_counter() - t0) / len(sample) * 1000
    t0 = time.perf_counter()
    for text in sample:
        lexical_features([text])
    lex_ms = (time.perf_counter() - t0) / len(sample) * 1000
    cfg = best["config"]
    sub = train.take(np.arange(len(train)) < 100)
    model, _ = tn.fit(
        cfg, train.take(np.arange(len(train)) < 400), settings.seed, epochs=1
    )  # same cost as a trained one
    t0 = time.perf_counter()
    for i in range(100):
        tn.proba(cfg, model, sub.take(np.arange(len(sub)) == i))
    head_ms = (time.perf_counter() - t0) / 100 * 1000
    token_ms = None
    if cfg["kind"] == "attn":
        t0 = time.perf_counter()
        for text in sample[:50]:
            embedder.token_states([text])
        token_ms = (time.perf_counter() - t0) / 50 * 1000

    # ---- written report
    md = ["# Rasgos léxicos y red con atención (día 3, segunda ronda)", ""]
    md += [
        "Mismos pliegues sin fuga (5, agrupados) y dominio excluido, 3 semillas (la regresión logística es determinista: una sola corrida), "
        "pesos por clase, Adam y early stopping con el 10 % interno de las reales. Los sintéticos solo entran al entrenamiento, con peso 0, 0.3 o 1. "
        "Evaluación solo con oraciones reales de train. Puntaje = promedio de F1 CV y F1 dominio excluido.",
        "",
        "## Comparación",
        "",
        "| configuración | F1 macro CV | F1 macro dominio excluido | puntaje | recall EXCEPTION | recall CONDITION | AUC real vs. sintético |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in ranked:
        a = auc[family_auc[family(r["config"])]]["all"]
        md.append(
            f"| {r['config']['name']} | {r['cv_macro_f1'][0]:.3f} ± {r['cv_macro_f1'][1]:.3f} | "
            f"{r['lodo_macro_f1'][0]:.3f} ± {r['lodo_macro_f1'][1]:.3f} | {r['score']:.3f} | "
            f"{r['recall']['EXCEPTION']:.2f} | {r['recall']['CONDITION']:.2f} | {a:.3f} |"
        )
    md += [
        "",
        "Referencia de la primera ronda (sin banderas, mismas semillas, early stopping con 1/8): "
        "regresión logística 0.58 / 0.46, mejor MLP 0.54 / 0.43 (CV / dominio excluido); `reports/nn_cv.md`.",
        "",
        "### AUC real vs. sintético por representación",
        "",
        "Un clasificador (regresión logística, validación cruzada agrupada) intenta distinguir una oración real de una sintética usando solo la "
        "representación de entrada de la red. 0.5 = indistinguibles; cerca de 1 = el estilo sintético se reconoce y la red podría aprenderlo en vez de la clase. "
        "No depende del peso de los sintéticos; el vector de atención sale de una cabeza entrenada con `attn_syn1.0`.",
        "",
        "| representación | todas | solo EXCEPTION | solo CONDITION |",
        "|---|---|---|---|",
    ]
    md += [f"| {k} | {v['all']:.3f} | {v['EXCEPTION']:.3f} | {v['CONDITION']:.3f} |" for k, v in auc.items()]
    md += [
        "",
        "### F1 macro por dominio excluido",
        "",
        "| configuración | " + " | ".join(tn.DOMAINS) + " |",
        "|---|" + "---|" * len(tn.DOMAINS),
    ]
    md += [
        f"| {r['config']['name']} | " + " | ".join(f"{r['lodo_by_domain'][d]:.3f}" for d in tn.DOMAINS) + " |"
        for r in ranked
    ]
    pc = None
    cv_best = summarize(y_real, oof_best.argmax(1))
    pc = cv_best["per_class"]
    md += ["", f"## Mejor configuración: `{best['config']['name']}` (semilla 42, fuera de muestra)", "", f"Accuracy {cv_best['accuracy']:.3f} · F1 macro {cv_best['macro_f1']:.3f}", "", "| clase | precisión | recall | F1 | soporte |", "|---|---|---|---|---|"]  # fmt: skip
    md += [
        f"| {c} | {pc[c]['precision']:.2f} | {pc[c]['recall']:.2f} | {pc[c]['f1']:.2f} | {pc[c]['support']} |"
        for c in CLASSES
    ]
    md += ["", f"## Atención: {N_EXAMPLES} ejemplos de EXCEPTION y {N_EXAMPLES} de CONDITION", ""]
    md += [
        f"Cabeza de atención: `{best_attn['config']['name']}` (CV {attn_cv['macro_f1']:.3f} con semilla 42), con las palabras de mayor atención de cada oración "
        "(modelo entrenado sin esa oración). 'Mejor' es la predicción de la configuración ganadora; 'atención', la de la cabeza con atención.",
        "",
    ]
    for c, items in examples.items():
        md += [
            f"### {c}",
            "",
            "| dominio | real | mejor | atención | 3 palabras con más atención | texto |",
            "|---|---|---|---|---|---|",
        ]
        for x in items:
            w = ", ".join(f"{t} ({100 * v:.0f} %)" for t, v in x["words"])
            md.append(f"| {x['domain']} | {c} | {x['pred_best']} | {x['pred_attn']} | {w} | {x['text']} |")
        md.append("")
    md += ["## Umbral del filtro (configuración ganadora, fuera de muestra)", "", "| umbral | oraciones OTHER seguras | útiles llamadas OTHER | precisión de OTHER |", "|---|---|---|---|"]  # fmt: skip
    md += [
        f"| {t['threshold']} | {100 * t['saving']:.1f} % | {100 * t['leak']:.1f} % | {100 * t['other_precision']:.1f} % |"
        for t in thresholds
    ]
    md += ["", f"Con la regla anterior (menor umbral con fuga ≤ {100 * LEAK_TARGET:.0f} %) el umbral sería **{chosen['threshold']}**. Primera ronda: 0.9 con 19.1 % de ahorro y 2.5 % de fuga.", "", "![umbral](threshold.png)", ""]  # fmt: skip
    md += ["## Tiempo de inferencia por oración (CPU, una oración a la vez)", "", "| paso | ms |", "|---|---|", f"| e5-small (embedding de la oración) | {e5_ms:.1f} |", f"| banderas léxicas | {lex_ms:.2f} |", f"| cabeza `{cfg['name']}` | {head_ms:.2f} |"]  # fmt: skip
    if token_ms is not None:
        md.append(f"| e5-small con estados por token | {token_ms:.1f} |")
    md += ["", f"Total aproximado: {e5_ms + lex_ms + head_ms:.1f} ms por oración; lo domina e5, no la cabeza.", ""]
    (out_dir / "lexical_attention.md").write_text("\n".join(md), encoding="utf-8", newline="\n")
    (out_dir / "lexical_attention.json").write_text(
        json.dumps(
            {
                "auc": auc,
                "thresholds": thresholds,
                "examples": examples,
                "latency_ms": {"e5": e5_ms, "lexical": lex_ms, "head": head_ms, "e5_tokens": token_ms},
                "best": best["config"]["name"],
                "best_attention": best_attn["config"]["name"],
            },
            ensure_ascii=False,
        ),  # fmt: skip
        encoding="utf-8",
        newline="\n",
    )
    print(f"listo en {time.time() - started:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
