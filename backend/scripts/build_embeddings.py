"""Embeddings of day 2 (DECISIONS §3, §15.9): sentences to .npy and chunks to ChromaDB.

Usage (from backend/):
    python scripts/build_embeddings.py              # sentences + chunks
    python scripts/build_embeddings.py --only sentences|chunks
    python scripts/build_embeddings.py --model intfloat/multilingual-e5-large   # sentences only, for the classifier

Sentences (train, test_in, test_out: real, mined and synthetic) go to `storage/embeddings/sentences.npy`
(float32, one row per id of `sentences_index.json`, same order). Chunks go to the Chroma collection
`chunks` (cosine space, our own vectors) with document, page, section_title and section_ref metadata.
Both use `passage: ` and normalized vectors. Time and peak memory are written to
`reports/embeddings_report.md`. Everything is regenerable, so `storage/` stays out of git.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
warnings.filterwarnings("ignore")

import numpy as np  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import create_db_engine  # noqa: E402
from app.models import Chunk, Document, Sentence  # noqa: E402
from app.services.ai.embeddings.e5 import DIMENSIONS, MODEL_NAME, E5Embedder  # noqa: E402
from app.services.ai.neural_network.data import encoder_dir  # noqa: E402

SENTENCE_BATCH = 256  # texts per progress step (sentence-transformers batches inside, by length)
CHUNK_BATCH = 64
CHROMA_BATCH = 500
SPLIT_FILES = ("train", "test_in", "test_out")


def rss_mb() -> float:
    try:
        import psutil

        return psutil.Process().memory_info().rss / 2**20
    except ImportError:  # pragma: no cover - psutil is only used to measure
        return float("nan")


def embed_in_batches(embedder: E5Embedder, texts: list[str], step: int, label: str, peak: list[float]) -> np.ndarray:
    parts = []
    for start in range(0, len(texts), step):
        parts.append(embedder.embed(texts[start : start + step], batch_size=32))
        peak[0] = max(peak[0], rss_mb())
        done = min(start + step, len(texts))
        print(f"  {label}: {done}/{len(texts)}  RSS {rss_mb():.0f} MB  {datetime.now():%H:%M:%S}", flush=True)
    return np.vstack(parts) if parts else np.zeros((0, DIMENSIONS), dtype=np.float32)


def build_sentences(embedder: E5Embedder, out_dir: Path, peak: list[float]) -> dict:
    datasets = get_settings().datasets_dir
    index, texts = [], []
    for split in SPLIT_FILES:
        for line in (datasets / f"{split}.jsonl").read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            index.append({"id": row["id"], "split": row["split"], "label_source": row["label_source"]})
            texts.append(row["text"])
    ids = [i["id"] for i in index]
    if len(set(ids)) != len(ids):
        raise SystemExit("hay ids repetidos entre train, test_in y test_out")
    started = time.time()
    matrix = embed_in_batches(embedder, texts, SENTENCE_BATCH, "oraciones", peak)
    seconds = time.time() - started
    out_dir.mkdir(parents=True, exist_ok=True)
    np.save(out_dir / "sentences.npy", matrix)
    (out_dir / "sentences_index.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8", newline="\n")
    norms = np.linalg.norm(matrix, axis=1)
    return {
        "rows": len(index),
        "seconds": seconds,
        "min_norm": float(norms.min()),
        "max_norm": float(norms.max()),
        "file_mb": (out_dir / "sentences.npy").stat().st_size / 2**20,
    }


def build_chunks(embedder: E5Embedder, peak: list[float]) -> dict:
    import chromadb

    with Session(create_db_engine()) as session:
        docs = {d.id: d for d in session.scalars(select(Document))}
        sections = {
            (s.document_id, s.ordinal): s.section_ref for s in session.scalars(select(Sentence)) if s.section_ref
        }
        chunks = list(session.scalars(select(Chunk).order_by(Chunk.document_id, Chunk.ordinal)))
        records = []
        for c in chunks:
            ref = next(
                (sections[(c.document_id, o)] for o in range(c.sentence_start, c.sentence_end + 1) if (c.document_id, o) in sections),
                "",
            )  # fmt: skip
            doc = docs[c.document_id]
            records.append(
                {
                    "id": c.id,
                    "text": c.text,
                    "meta": {
                        "document_id": c.document_id,
                        "document": doc.stats.get("source_id") or doc.title,
                        "title": doc.title,
                        "page_start": c.page_start,
                        "page_end": c.page_end,
                        "section_title": c.section_title or "",
                        "section_ref": ref or "",
                    },
                }
            )
    tokenizer = embedder.model.tokenizer
    limit = embedder.model.max_seq_length
    too_long = sum(1 for r in records if len(tokenizer("passage: " + r["text"])["input_ids"]) > limit)
    started = time.time()
    matrix = embed_in_batches(embedder, [r["text"] for r in records], CHUNK_BATCH, "fragmentos", peak)
    seconds = time.time() - started
    client = chromadb.PersistentClient(path=str(get_settings().chroma_dir))
    try:
        client.delete_collection("chunks")
    except Exception:  # the collection did not exist yet
        pass
    collection = client.create_collection("chunks", metadata={"hnsw:space": "cosine"})
    for start in range(0, len(records), CHROMA_BATCH):
        batch = records[start : start + CHROMA_BATCH]
        collection.add(
            ids=[r["id"] for r in batch],
            embeddings=matrix[start : start + CHROMA_BATCH].tolist(),
            documents=[r["text"] for r in batch],
            metadatas=[r["meta"] for r in batch],
        )
    return {
        "rows": len(records),
        "seconds": seconds,
        "too_long": too_long,
        "max_tokens": limit,
        "stored": collection.count(),
    }


def write_report(sentences: dict | None, chunks: dict | None, total_seconds: float, peak_mb: float) -> None:
    md = ["# Reporte de embeddings (día 2)", ""]
    md += [f"- Modelo: `{MODEL_NAME}` ({DIMENSIONS} dims, prefijo `passage: `, normalizados, CPU)."]
    md += [f"- Total: {total_seconds:.0f} s; memoria máxima del proceso (RSS): {peak_mb:.0f} MB.", ""]
    if sentences:
        md += [
            "## Oraciones (`storage/embeddings/sentences.npy` + `sentences_index.json`)",
            "",
            f"- Filas: {sentences['rows']} (train + test_in + test_out); {sentences['seconds']:.0f} s "
            f"({sentences['rows'] / max(sentences['seconds'], 1e-9):.0f} oraciones/s); archivo {sentences['file_mb']:.1f} MB.",
            f"- Norma L2 de los vectores: mín {sentences['min_norm']:.4f}, máx {sentences['max_norm']:.4f} (deben ser 1).",
            "",
        ]
    if chunks:
        md += [
            "## Fragmentos (ChromaDB, colección `chunks`, coseno)",
            "",
            f"- Fragmentos: {chunks['rows']} (guardados en Chroma: {chunks['stored']}); {chunks['seconds']:.0f} s.",
            f"- Fragmentos que superan {chunks['max_tokens']} tokens (se truncan al embeber): {chunks['too_long']}.",
            "- Metadatos: `document_id, document, title, page_start, page_end, section_title, section_ref`.",
            "",
        ]
    path = get_settings().reports_dir / "embeddings_report.md"
    path.write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(md))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=["sentences", "chunks"], default=None)
    parser.add_argument(
        "--model", default=MODEL_NAME, help="another encoder for the classifier (day 7): sentences only, own folder"
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if args.model != MODEL_NAME:
        if args.only == "chunks":
            raise SystemExit("los fragmentos (RAG, fusión) siguen con e5-small: --model solo vale para las oraciones")
        args.only = (
            "sentences"  # Chroma and the knowledge engine keep the default model (their thresholds depend on it)
        )
    embedder = E5Embedder(args.model)
    peak = [rss_mb()]
    started = time.time()
    print(f"cargando {args.model} …", flush=True)
    _ = embedder.model
    print(f"modelo listo en {time.time() - started:.0f} s (RSS {rss_mb():.0f} MB)", flush=True)
    out_dir = encoder_dir(args.model)
    sentences = build_sentences(embedder, out_dir, peak) if args.only in (None, "sentences") else None
    chunks = build_chunks(embedder, peak) if args.only in (None, "chunks") else None
    if args.model == MODEL_NAME:
        write_report(sentences, chunks, time.time() - started, peak[0])
    else:  # the day 2 report describes e5-small: do not overwrite it
        print(f"{args.model}: {sentences} en {time.time() - started:.0f} s, RSS máx {peak[0]:.0f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
