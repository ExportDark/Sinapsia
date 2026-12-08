"""Day 7: the classifier against the hand-reviewed test sets -> reports/final/ (DECISIONS §12).

Usage (from backend/):  python scripts/final_report.py [--classifier classifier_v1.pt] [--out final]
(after the review of data/review/test_review.csv; needs trained_models/). Default: the system's classifier (v2).

The reference is the blind review (data/review/test_review.csv: by the owner with review_cli.py, or by Claude, as
DECISIONS §4 records). Against it, per test set (in domain and out of domain): the network, the LR + flags baseline
trained with the same encoder and Claude's labels (the teacher of train).
Per class precision/recall/F1, accuracy, macro F1, confusion matrices, time per sentence, and the agreement
(Cohen's kappa) between Claude and the human. Gemini Flash is compared when its labels exist (`build_dataset.py flash-test`).

Outputs: metrics.json, confusion_test_in.png, confusion_test_out.png, f1_by_class.png and RESULTS.md. With an
unfinished review it still runs on the reviewed sentences and marks the report as partial."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
import uuid
import warnings
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
warnings.filterwarnings("ignore")

import numpy as np  # noqa: E402
from sklearn.metrics import cohen_kappa_score  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.services.ai.llm.checkpoint import JsonlCheckpoint  # noqa: E402
from app.services.ai.neural_network.classifier import DEFAULT_FILE, V1_FILE, SentenceClassifier  # noqa: E402
from app.services.ai.neural_network.data import CLASSES  # noqa: E402
from app.services.ai.neural_network.metrics import summarize  # noqa: E402

SPLITS = {"test_in": "En dominio", "test_out": "Fuera de dominio"}
SYSTEMS = {
    "network": "Red neuronal",
    "baseline": "LR + banderas",
    "claude": "Claude (maestro)",
    "flash": "Gemini Flash",
}
NAMES = {"RULE": "Regla", "CONDITION": "Condición", "PROCESS": "Proceso", "EXCEPTION": "Excepción", "OTHER": "Otro"}


def load_human_labels(path: Path) -> dict[str, str]:
    """id -> label of the reviewed rows (the CSV of review_cli.py)."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        return {r["id"]: r["human_label"] for r in csv.DictReader(f) if r["human_label"] in CLASSES}


def load_flash_labels(rows: list[dict], labels_dir: Path) -> dict[str, str]:
    """Dataset id -> Gemini Flash label (`build_dataset.py flash-test`). Flash labels are keyed by sentence uuid,
    which is deterministic: uuid5(uuid5(URL, "sinapsia:<source>"), "s<ordinal>"), as ingest_corpus.py builds it."""
    raw: dict[str, dict] = {}
    for name in ("flash_real_labels.jsonl", "flash_test_labels.jsonl"):
        path = labels_dir / name
        if path.exists():
            raw.update(JsonlCheckpoint(path).load())
    out = {}
    for r in rows:
        doc_uuid = uuid.uuid5(uuid.NAMESPACE_URL, f"sinapsia:{r['doc_id']}")
        key = str(uuid.uuid5(doc_uuid, f"s{int(r['id'].rpartition('-')[2])}"))
        if key in raw and raw[key]["label"] in CLASSES:
            out[r["id"]] = raw[key]["label"]
    return out


def load_test_rows(datasets_dir: Path) -> list[dict]:
    rows = []
    for split in SPLITS:
        for line in (datasets_dir / f"{split}.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return rows


def evaluate(rows: list[dict], human: dict[str, str], predictions: dict[str, dict[str, str]]) -> dict:
    """Metrics of every system against the human labels, per split, on the reviewed rows only."""
    out = {}
    index = {c: i for i, c in enumerate(CLASSES)}
    for split in SPLITS:
        ids = [r["id"] for r in rows if r["split"] == split]
        reviewed = [i for i in ids if i in human]
        if not reviewed:
            out[split] = {"n": len(ids), "reviewed": 0, "systems": {}}
            continue
        y = np.array([index[human[i]] for i in reviewed])
        systems = {}
        for name, labels in predictions.items():
            covered = [k for k, i in enumerate(reviewed) if i in labels]  # Flash may lack some sentences
            if covered:
                systems[name] = summarize(y[covered], np.array([index[labels[reviewed[k]]] for k in covered]))
                systems[name]["n"] = len(covered)
        kappa = None
        if "claude" in predictions:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                value = cohen_kappa_score([human[i] for i in reviewed], [predictions["claude"][i] for i in reviewed])
            kappa = None if np.isnan(value) else float(value)  # undefined with a single label in common
        out[split] = {
            "n": len(ids),
            "reviewed": len(reviewed),
            "systems": systems,
            "kappa_claude_human": kappa,
        }
    return out


def plot_confusion(result: dict, split: str, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    names = [n for n in SYSTEMS if n in result[split]["systems"]]
    fig, axes = plt.subplots(1, len(names), figsize=(4.2 * len(names), 4.2))
    for ax, name in zip(np.atleast_1d(axes), names, strict=True):
        matrix = np.array(result[split]["systems"][name]["confusion"])
        ax.imshow(matrix, cmap="Blues")
        for (i, j), v in np.ndenumerate(matrix):
            ax.text(j, i, str(v), ha="center", va="center", color="white" if v > matrix.max() / 2 else "black")
        labels = [NAMES[c] for c in CLASSES]
        ax.set_xticks(range(len(CLASSES)), labels, rotation=45, ha="right")
        ax.set_yticks(range(len(CLASSES)), labels)
        ax.set_xlabel("Predicción")
        ax.set_title(SYSTEMS[name])
    np.atleast_1d(axes)[0].set_ylabel("Etiqueta humana")
    fig.suptitle(f"Matriz de confusión: {SPLITS[split].lower()} ({result[split]['reviewed']} oraciones)")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)


def plot_f1(result: dict, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    splits = [s for s in SPLITS if result[s]["systems"]]
    fig, axes = plt.subplots(1, len(splits), figsize=(6.5 * len(splits), 4), sharey=True)
    width = 0.8 / len(SYSTEMS)
    for ax, split in zip(np.atleast_1d(axes), splits, strict=True):
        shown = [n for n in SYSTEMS if n in result[split]["systems"]]
        for k, name in enumerate(shown):
            per_class = result[split]["systems"][name]["per_class"]
            values = [per_class[c]["f1"] for c in CLASSES]
            ax.bar(np.arange(len(CLASSES)) + (k - (len(shown) - 1) / 2) * width, values, width, label=SYSTEMS[name])
        ax.set_xticks(range(len(CLASSES)), [NAMES[c] for c in CLASSES])
        ax.set_ylim(0, 1)
        ax.set_title(SPLITS[split])
    np.atleast_1d(axes)[0].set_ylabel("F1")
    handles, labels = np.atleast_1d(axes)[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=len(labels), frameon=False)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(path, dpi=120)
    plt.close(fig)


def markdown(
    result: dict, timing: dict[str, float], partial: bool, classifier_file: str, flash: bool = False
) -> list[str]:
    md = ["# Reporte final del clasificador", ""]
    if partial:
        md += [
            "> **Parcial:** la revisión humana no está terminada; las cifras son solo de las oraciones revisadas.",
            "",
        ]
    md += [
        "Referencia: la revisión a ciegas de la prueba (`data/review/test_review.csv`; ver DECISIONS §4 para quién la "
        f"hizo). Se comparan la red (`trained_models/{classifier_file}`), el baseline LR + banderas y las etiquetas "
        "de Claude por lotes (el maestro de train)"
        + (
            " y las de Gemini Flash (`build_dataset.py flash-test`)."
            if flash
            else ". La comparación con Flash queda pendiente."
        ),
        "",
        "## Resumen",
        "",
        "| Prueba | Revisadas | Sistema | F1 macro | Exactitud |",
        "|---|---|---|---|---|",
    ]
    for split, title in SPLITS.items():
        for name, label in SYSTEMS.items():
            s = result[split]["systems"].get(name)
            if s:
                md.append(
                    f"| {title} | {result[split]['reviewed']}/{result[split]['n']} | {label} | "
                    f"{s['macro_f1_present']:.3f} | {s['accuracy']:.3f} |"
                )
    md += ["", "F1 macro sobre las clases presentes en cada prueba (la de dominio no trae todas).", ""]
    for split, title in SPLITS.items():
        r = result[split]
        if not r["systems"]:
            continue
        shown = [n for n in SYSTEMS if n in r["systems"]]
        md += [f"## {title}", "", "| Clase | Soporte | " + " | ".join(f"F1 {SYSTEMS[n]}" for n in shown) + " |"]
        md.append("|---|---|" + "---|" * len(shown))
        for c in CLASSES:
            support = r["systems"]["network"]["per_class"][c]["support"]
            cells = [f"{r['systems'][n]['per_class'][c]['f1']:.3f}" for n in shown]
            md.append(f"| {NAMES[c]} | {support} | " + " | ".join(cells) + " |")
        if r.get("kappa_claude_human") is not None:
            md += ["", f"Acuerdo Claude vs. humano (kappa de Cohen): {r['kappa_claude_human']:.3f}."]
        md += ["", f"![Matriz de confusión]({f'confusion_{split}.png'})", ""]
    gap = None
    if result["test_in"]["systems"] and result["test_out"]["systems"]:
        gap = (
            result["test_in"]["systems"]["network"]["macro_f1_present"]
            - result["test_out"]["systems"]["network"]["macro_f1_present"]
        )
    md += ["## Metas (DECISIONS §12)", ""]
    if result["test_in"]["systems"]:
        f1_in = result["test_in"]["systems"]["network"]["macro_f1_present"]
        md.append(f"- F1 macro ≥ 0.75 en dominio: {'se cumple' if f1_in >= 0.75 else 'no se cumple'} ({f1_in:.3f}).")
    if gap is not None:
        ok = gap <= 0.10
        md.append(
            f"- Fuera de dominio no más de ~10 puntos abajo: {'se cumple' if ok else 'no se cumple'} "
            f"({100 * gap:.0f} puntos de diferencia)."
        )
    md += [
        "",
        "## Tiempo por oración",
        "",
        *[f"- {SYSTEMS[n]}: {1000 * t:.1f} ms (e5 + banderas incluidos, CPU)." for n, t in timing.items()],
        *(
            [
                "- Gemini Flash: 180 oraciones en lotes de 100 (2 solicitudes si no hay reintentos), sin costo en la cuota gratuita "
                "(20 solicitudes al día); requiere red y la API key, y a veces responde 503. La red corre local y sin costo."
            ]
            if flash
            else []
        ),
        "",
        "![F1 por clase](f1_by_class.png)",
        "",
    ]
    return md


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--classifier", default=DEFAULT_FILE, help=f"file in trained_models/ ({V1_FILE} = day 3)")
    parser.add_argument("--out", default="final", help="folder under reports/")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    settings = get_settings()
    human = load_human_labels(settings.data_dir / "review" / "test_review.csv")
    if not human:
        print("No hay etiquetas humanas: corre primero `python scripts/review_cli.py`.")
        return 1
    rows = load_test_rows(settings.datasets_dir)
    reviewed = [r for r in rows if r["id"] in human]
    partial = len(reviewed) < len(rows)
    print(f"{len(reviewed)}/{len(rows)} oraciones revisadas{' (reporte parcial)' if partial else ''}")

    import joblib

    from app.services.ai.neural_network import baseline

    texts = [r["text"] for r in reviewed]
    classifier = SentenceClassifier.load(settings.trained_models_dir / args.classifier)
    classifier.features(texts[:2])  # load e5 before timing
    start = time.perf_counter()
    features = classifier.features(texts)
    feature_time = time.perf_counter() - start
    start = time.perf_counter()
    network = classifier.predict_proba(texts).argmax(1)
    network_time = time.perf_counter() - start
    baseline_file = "baseline_logreg_lex.joblib" if args.classifier == V1_FILE else "baseline_logreg_lex_day7.joblib"
    lr = joblib.load(settings.trained_models_dir / baseline_file)
    start = time.perf_counter()
    lr_pred = baseline.predict_proba(lr, features).argmax(1)
    lr_time = time.perf_counter() - start + feature_time
    predictions = {
        "network": {r["id"]: CLASSES[p] for r, p in zip(reviewed, network, strict=True)},
        "baseline": {r["id"]: CLASSES[p] for r, p in zip(reviewed, lr_pred, strict=True)},
        "claude": {r["id"]: r["label"] for r in reviewed},
    }
    flash = load_flash_labels(reviewed, settings.data_dir / "labels")
    if flash:
        predictions["flash"] = flash
    timing = {"network": network_time / len(texts), "baseline": lr_time / len(texts)}

    result = evaluate(rows, human, predictions)
    out_dir = settings.reports_dir / args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {"partial": partial, "timing_s_per_sentence": timing, "splits": result}
    (out_dir / "metrics.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for split in SPLITS:
        if result[split]["systems"]:
            plot_confusion(result, split, out_dir / f"confusion_{split}.png")
    plot_f1(result, out_dir / "f1_by_class.png")
    report = markdown(result, timing, partial, args.classifier, bool(flash))
    (out_dir / "RESULTS.md").write_text("\n".join(report), encoding="utf-8")
    for split, title in SPLITS.items():
        s = result[split]["systems"].get("network")
        if s:
            print(f"{title}: F1 macro de la red {s['macro_f1_present']:.3f} ({result[split]['reviewed']} oraciones)")
    print(f"Escrito {out_dir / 'RESULTS.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
