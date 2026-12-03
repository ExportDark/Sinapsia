"""Labeling by Claude, the teacher of the distillation (DECISIONS §4): show a batch, save its labels.

Usage (from backend/):
    python scripts/claude_label.py SET status            # how many are done / pending
    python scripts/claude_label.py SET show              # prints the guide + the next batch of 100, numbered
    python scripts/claude_label.py SET save "1R 2O* 3P ..."   # saves that batch (R C P E O; * = garbled)
    python scripts/claude_label.py validation compare    # Claude vs. Flash on the 70 validation sentences

SET is `validation` (50 new + 20 exception sentences), `real` (train, test_in, test_out; in that
order), `mined` (real train sentences left out by the per-domain cap that carry exception/requirement
markers) or `synthetic` (generated candidates, for the consistency filter). Every batch is appended to
data/labels/claude_<SET>_labels.jsonl right after `save`, so the work can stop and resume anywhere.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(BACKEND_DIR / "scripts"))

import build_dataset as bd  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.services.ai.llm.checkpoint import JsonlCheckpoint  # noqa: E402
from app.services.ai.llm.labeling import GUIDE  # noqa: E402

BATCH = 100
SHOW_CHARS = 700  # longer sentences are cut for display; the marker says how much is missing
CODES = {"R": "RULE", "C": "CONDITION", "P": "PROCESS", "E": "EXCEPTION", "O": "OTHER"}
TOKEN = re.compile(r"^(\d+)([RCPEO])(\*?)$")
GUIDE_VERSION = "g" + hashlib.sha1(GUIDE.encode("utf-8")).hexdigest()[:8]
VALIDATION_STAGES = ("validation2", "exceptions")  # data/<stage>/<stage>_sample.jsonl


def units_for(name: str) -> list[tuple[str, str]]:
    """(id, text) pairs of a set, in a fixed order."""
    settings = get_settings()
    if name == "validation":
        out: list[tuple[str, str]] = []
        for stage in VALIDATION_STAGES:
            path = settings.data_dir / stage / f"{stage}_sample.jsonl"
            for line in path.read_text(encoding="utf-8").splitlines():
                rec = json.loads(line)
                out.append((rec["pilot_id"], rec["text"]))
        return out
    if name == "real":
        with bd.Session(bd.create_db_engine()) as session:
            units, _, _ = bd.plan_real(session)
        order = {"train": 0, "test_in": 1, "test_out": 2}
        return [(u.id, u.text) for u in sorted(units, key=lambda u: order[u.split])]  # stable: keeps plan order
    if name == "mined":  # a candidate that is already labeled as a real sentence is not labeled twice
        real_done = checkpoint("real").load()
        return [(u.id, u.text) for u in bd.mining_candidates() if u.id not in real_done]
    if name == "synthetic":
        generated = JsonlCheckpoint(bd.labels_dir() / "synthetic_generated.jsonl").load()
        with bd.Session(bd.create_db_engine()) as session:
            real_texts = bd.all_real_texts(session)
        cands, _ = bd.synthetic_candidates(generated, real_texts)
        return [(c["id"], c["text"]) for c in cands]
    raise SystemExit(f"unknown set {name}")


def checkpoint(name: str) -> JsonlCheckpoint:
    return JsonlCheckpoint(bd.labels_dir() / f"claude_{name}_labels.jsonl")


def pending_batch(name: str) -> tuple[list[tuple[str, str]], int, int]:
    units = units_for(name)
    done = checkpoint(name).load()
    pending = [u for u in units if u[0] not in done]
    return pending[:BATCH], len(done), len(pending)


def cmd_status(name: str) -> None:
    units = units_for(name)
    done = checkpoint(name).load()
    mine = [u for u in units if u[0] in done]
    print(f"{name}: {len(mine)}/{len(units)} etiquetadas por Claude, {len(units) - len(mine)} pendientes")
    print("por clase:", dict(Counter(done[u[0]]["label"] for u in mine)))


def cmd_show(name: str) -> None:
    batch, n_done, n_pending = pending_batch(name)
    if not batch:
        print("Nada pendiente.")
        return
    guide = GUIDE.split("EJEMPLOS (de distintos sectores)")[0]
    print(f"=== GUÍA {GUIDE_VERSION} (releer antes de etiquetar) ===")
    print(guide)
    print(
        "Códigos: R=RULE C=CONDITION P=PROCESS E=EXCEPTION O=OTHER; agrega * si es basura (garbled). Ej.: 1R 2O 3P* ..."
    )
    print(f"=== LOTE {name}: {len(batch)} oraciones ({n_done} hechas, {n_pending} pendientes) ===")
    for n, (_, text) in enumerate(batch, start=1):
        flat = " ".join(text.split())
        if len(flat) > SHOW_CHARS:
            flat = flat[:SHOW_CHARS] + f" […+{len(flat) - SHOW_CHARS} car.]"
        print(f"{n}| {flat}")


def parse_labels(spec: str, size: int) -> dict[int, tuple[str, bool]]:
    parsed: dict[int, tuple[str, bool]] = {}
    for token in spec.split():
        m = TOKEN.match(token)
        if not m:
            raise SystemExit(f"token inválido: {token!r}")
        n = int(m.group(1))
        if n in parsed:
            raise SystemExit(f"número repetido: {n}")
        parsed[n] = (CODES[m.group(2)], bool(m.group(3)))
    missing = sorted(set(range(1, size + 1)) - set(parsed))
    extra = sorted(set(parsed) - set(range(1, size + 1)))
    if missing or extra:
        raise SystemExit(f"faltan {missing} / sobran {extra}")
    return parsed


def cmd_save(name: str, spec: str) -> None:
    batch, n_done, _ = pending_batch(name)
    labels = parse_labels(spec, len(batch))
    index = n_done // BATCH + 1
    checkpoint(name).append(
        {
            "key": uid,
            "label": labels[n][0],
            "garbled": labels[n][1],
            "label_source": "claude",
            "guide": GUIDE_VERSION,
            "batch": index,
        }
        for n, (uid, _) in enumerate(batch, start=1)
    )
    print(
        f"guardado el lote {index} ({len(batch)} oraciones); distribución: {dict(Counter(v[0] for v in labels.values()))}"
    )
    cmd_status(name)


def kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def cmd_compare_validation() -> None:
    """Claude (fresh labels) vs. Flash, and vs. Claude's own earlier labels, on the 70 validation sentences."""
    settings = get_settings()
    mine = checkpoint("validation").load()
    texts = dict(units_for("validation"))
    flash: dict[str, str] = {}
    before: dict[str, str] = {}
    for stage in VALIDATION_STAGES:
        folder = settings.data_dir / stage
        flash.update(json.loads((folder / "gemini_labels.json").read_text(encoding="utf-8")))
        before.update(
            {k: v["label"] for k, v in json.loads((folder / "claude_labels.json").read_text(encoding="utf-8")).items()}
        )
    flash_garbled = {
        i
        for stage in VALIDATION_STAGES
        for i in json.loads((settings.data_dir / stage / "gemini_garbled.json").read_text(encoding="utf-8"))
    }
    ids = sorted(texts)
    groups = {
        "50 nuevas (w)": [i for i in ids if i.startswith("w")],
        "20 excepción (x)": [i for i in ids if i.startswith("x")],
        "las 70": ids,
    }
    for title, group in groups.items():
        a, b = [mine[i]["label"] for i in group], [flash[i] for i in group]
        agree = sum(x == y for x, y in zip(a, b, strict=True))
        print(
            f"{title}: Claude vs. Flash {agree}/{len(group)} = {100 * agree / len(group):.1f} %, kappa {kappa(a, b):.3f}"
        )
    a, b = [mine[i]["label"] for i in ids], [before[i] for i in ids]
    print(
        f"consistencia de Claude consigo mismo (etiquetas anteriores): {sum(x == y for x, y in zip(a, b, strict=True))}/70"
    )
    mine_garbled = {i for i in ids if mine[i]["garbled"]}
    print(
        f"garbled: Claude {len(mine_garbled)}, Flash {len(flash_garbled & set(ids))}, ambos {len(mine_garbled & flash_garbled)}"
    )
    classes = list(CODES.values())
    print("matriz (filas = Flash, columnas = Claude):")
    print("            " + " ".join(f"{c[:5]:>6}" for c in classes))
    for g in classes:
        print(
            f"{g:<11} "
            + " ".join(f"{sum(1 for i in ids if flash[i] == g and mine[i]['label'] == c):>6}" for c in classes)
        )
    print("desacuerdos:")
    for i in ids:
        if flash[i] != mine[i]["label"]:
            flat = " ".join(texts[i].split())
            print(f"- {i} Flash {flash[i]} / Claude {mine[i]['label']} (antes {before[i]}): {flat[:230]}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("set", choices=["validation", "real", "mined", "synthetic"])
    parser.add_argument("command", choices=["status", "show", "save", "compare"])
    parser.add_argument("labels", nargs="?")
    args = parser.parse_args()
    if args.command == "status":
        cmd_status(args.set)
    elif args.command == "show":
        cmd_show(args.set)
    elif args.command == "save":
        if not args.labels:
            raise SystemExit("falta la cadena de etiquetas")
        cmd_save(args.set, args.labels)
    else:
        cmd_compare_validation()
