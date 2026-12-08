"""Final classifier of the system: seed ensemble of the selected head + chunk-filter threshold.

Usage (from backend/, after `train_nn.py cv` and `train_nn.py select`):  python scripts/build_classifier.py
    day 3 (e5-small): python scripts/build_classifier.py --round day3   -> classifier_v1.pt
    day 7 (default):  python scripts/build_classifier.py               -> classifier_v2.pt (encoder from the selection)
1. Trains the selected head with every seed on ALL the data (real + synthetic at the selected weight) for the
   median best epoch of the cross-validation, and saves the classifier file with its metadata.
2. Trains the logistic-regression baseline (LR + flags) the same way: `trained_models/baseline_logreg_lex.joblib`.
3. Recomputes the chunk-filter threshold over the chunks of the training documents (DECISIONS §3): labeled
   sentences use the out-of-fold ensemble probabilities, the rest the final ensemble (they were never trained on).
   Starts at 0.8 and rises by 0.05 until the leakage is <= 2 %. Writes `reports/<round>/threshold.json`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import warnings
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))
warnings.filterwarnings("ignore")

import joblib  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
import train_nn as tn  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import create_db_engine  # noqa: E402
from app.models import Chunk, Document, Sentence  # noqa: E402
from app.services.ai.llm.labeling import GUIDE  # noqa: E402
from app.services.ai.neural_network.classifier import DEFAULT_FILE, V1_FILE, SentenceClassifier, flags_version  # noqa: E402
from app.services.ai.neural_network.data import CLASSES, is_real, load_splits  # noqa: E402
from app.services.ai.neural_network.filtering import ChunkView, find_threshold  # noqa: E402
from app.services.ai.neural_network.lexical import FLAG_NAMES  # noqa: E402

OTHER = CLASSES.index("OTHER")


def chunk_views(train, ensemble_oof: np.ndarray, classifier: SentenceClassifier) -> list[ChunkView]:
    """One `ChunkView` per chunk of the training documents (see the module docstring)."""
    real = np.flatnonzero(is_real(train.rows))
    labeled = {}  # (source id, ordinal) -> (P(OTHER) out of fold, is useful)
    for pos, row_index in enumerate(real):
        row = train.rows[row_index]
        labeled[(row["doc_id"], int(row["id"].rpartition("-")[2]))] = (
            float(ensemble_oof[pos][OTHER]),
            row["label"] != "OTHER",
        )
    sources = {doc for doc, _ in labeled}
    views = []
    with Session(create_db_engine()) as session:
        docs = {
            d.id: d.stats["source_id"] for d in session.scalars(select(Document)) if d.stats.get("source_id") in sources
        }
        rest = []  # non-noise sentences without a label: predicted by the final ensemble
        sentences = {}
        for s in session.scalars(select(Sentence).where(Sentence.document_id.in_(docs))):
            key = (docs[s.document_id], s.ordinal)
            sentences[(s.document_id, s.ordinal)] = (s.is_noise, key)
            if not s.is_noise and key not in labeled:
                rest.append((key, s.text))
        probs = classifier.predict_proba([t for _, t in rest])
        predicted = {key: float(p[OTHER]) for (key, _), p in zip(rest, probs, strict=True)}
        for c in session.scalars(
            select(Chunk).where(Chunk.document_id.in_(docs)).order_by(Chunk.document_id, Chunk.ordinal)
        ):
            noise, p_other, useful = [], [], []
            for o in range(c.sentence_start, c.sentence_end + 1):
                if (c.document_id, o) not in sentences:
                    continue
                is_noise, key = sentences[(c.document_id, o)]
                noise.append(is_noise)
                if is_noise:
                    p_other.append(1.0)
                    useful.append(False)
                elif key in labeled:
                    p_other.append(labeled[key][0])
                    useful.append(labeled[key][1])
                else:
                    p_other.append(predicted[key])
                    useful.append(False)  # unknown truth: it can only make the chunk go to the LLM, never count as lost
            views.append(ChunkView(np.array(noise), np.array(p_other), np.array(useful)))
    return views


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--round", default="day7", help="day3 -> classifier_v1.pt, day7 -> classifier_v2.pt")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    torch.set_num_threads(8)
    tn.configure(args.round)
    reports = tn.round_dir()
    selection = json.loads((reports / tn.SELECTION).read_text(encoding="utf-8"))
    encoder = selection.get("encoder", tn.MODEL_NAME)
    tn.configure(args.round, encoder)
    file_name = V1_FILE if args.round == "day3" else DEFAULT_FILE
    config = selection["winner_config"]
    epochs = max(1, round(selection["median_best_epoch"]))
    train = load_splits(encoder)["train"]
    seeds = list(tn.SEEDS)
    print(
        f"{config['name']}: {epochs} epochs, seeds {seeds}, {len(train)} rows ({int(is_real(train.rows).sum())} real)"
    )

    states = []
    for seed in seeds:
        model, _ = tn.fit(config, train, seed, epochs=epochs)
        states.append({k: v.clone() for k, v in model.state_dict().items()})
    base_config = next(c for c in tn.CONFIGS if c["name"] == selection["baseline"])
    baseline_model, _ = tn.fit(base_config, train, seeds[0])
    models_dir = get_settings().trained_models_dir
    models_dir.mkdir(exist_ok=True)
    baseline_file = "baseline_logreg_lex.joblib" if args.round == "day3" else f"baseline_logreg_lex_{args.round}.joblib"
    joblib.dump(baseline_model, models_dir / baseline_file)

    metadata = {
        "config": config,
        "in_dim": tn.features(train).shape[1],
        "epochs": epochs,
        "seeds": seeds,
        "threshold": 0.8,  # replaced below
        "flags": {"names": FLAG_NAMES, "version": flags_version()},
        "guide_version": "g" + hashlib.sha1(GUIDE.encode("utf-8")).hexdigest()[:8],
        "embedding_model": encoder,
        "classes": CLASSES,
        "oof_metrics": {k: selection["ensemble"][k] for k in ("lodo_macro_f1", "lodo4_macro_f1", "score")}
        | {"cv_macro_f1": selection["ensemble"]["cv"]["macro_f1"]},
    }
    path = models_dir / file_name
    torch.save({"state_dicts": states, "metadata": metadata}, path)
    classifier = SentenceClassifier.load(path)

    z = np.load(tn.OOF_DIR / f"{config['name']}.npz")
    ensemble_oof = np.mean([z[f"cv_{s}"] for s in seeds], axis=0)
    chosen, tried = find_threshold(chunk_views(train, ensemble_oof, classifier))
    metadata["threshold"] = chosen["threshold"]
    torch.save({"state_dicts": states, "metadata": metadata}, path)
    (reports / "threshold.json").write_text(
        json.dumps({"chosen": chosen, "tried": tried}, indent=1), encoding="utf-8", newline="\n"
    )
    for t in tried:
        print(
            f"umbral {t['threshold']:.2f}: fuga {100 * t['leakage']:.2f} % ({t['lost']}/{t['chunks_with_useful']}), "
            f"fragmentos omitidos {t['skipped']}/{t['chunks']} = {100 * t['saved']:.1f} %"
        )
    print(f"umbral elegido: {chosen['threshold']:.2f}; guardado en {path.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
