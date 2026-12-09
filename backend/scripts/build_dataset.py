"""Dataset builder (ROADMAP day 2, step B; DECISIONS §3, §4 and §5).

Claude is the teacher (DECISIONS §4): real and synthetic sentences are labeled with
`scripts/claude_label.py` (data/labels/claude_*_labels.jsonl). Gemini is only used here to generate
synthetic sentences (Lite) and, when the free quota allows, to label the test as a reference.

Usage (from backend/):
    python scripts/build_dataset.py synthetic [--round N]  # generate candidates with GEMINI_MODEL_GENERATE
    python scripts/build_dataset.py flash-test             # Flash reference labels for the test (batches of 100)
    python scripts/build_dataset.py build                  # datasets/*.jsonl, review CSV and guide, report
                                                           # (then build_embeddings.py and make_folds.py)
    python scripts/build_dataset.py review-train           # data/review/train_review.md: train sentences the owner labels blind
    python scripts/build_dataset.py apply-train-review     # reads it back -> data/labels/audit_day8.jsonl + reports/day8/
    python scripts/build_dataset.py review-train-c         # day 8, round C: data/review/train_review_c.md (~450, blind)
    python scripts/build_dataset.py apply-train-review-c   # -> data/labels/audit_day8c.jsonl + reports/day8/train_review_c.md
    python scripts/build_dataset.py review-train-d         # round D (~640, best of each group first; partial answers fine)
    python scripts/build_dataset.py apply-train-review-d   # -> data/labels/audit_day8d.jsonl + reports/day8/train_review_d.md

`synthetic` and `flash-test` save their progress after every call (data/labels/*.jsonl). If the daily
quota runs out they stop, say when it resets, and the next run continues where it stopped. Add
`--max-batches N` to cap the calls of one run.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import re
import sys
import time
import warnings
from collections import Counter, defaultdict
from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
warnings.filterwarnings("ignore")

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import create_db_engine  # noqa: E402
from app.models import Document, Sentence  # noqa: E402
from app.schemas.labeling import Label  # noqa: E402
from app.schemas.synthetic import SyntheticBatch  # noqa: E402
from app.services.ai.llm.base import LLMError, QuotaExhaustedError  # noqa: E402
from app.services.ai.llm.checkpoint import JsonlCheckpoint  # noqa: E402
from app.services.ai.llm.gemini import GeminiProvider  # noqa: E402
from app.services.ai.llm.labeling import GUIDE, MissingLabelsError, label_batch  # noqa: E402
from app.services.ingestion.dedup import DedupReport, dedup, normalize_text  # noqa: E402
from app.services.ingestion.sampling import cap_list_units_stable  # noqa: E402

CLASSES = [label.value for label in Label]
REAL_CAP = 800  # real sentences per domain (DECISIONS §4)
N_FOLDS = 5  # cross-validation over the real train sentences; folds are set by make_folds.py (DECISIONS §4)
FOLD_TRAIN_SHARE = 1 - 1 / N_FOLDS  # real share seen by each fold's training set
MIN_PER_CLASS = 300  # in train, real + synthetic
TEST_OUT_SIZE = 100
TEST_OUT_PER_CLASS = 20
SYNTHETIC_TARGET = 1500
SYNTHETIC_MIN_PER_CLASS = 150  # every class gets some synthetic variety
KEEP_RATE = 0.75  # expected share of synthetic sentences that survive the consistency filter
CELL_MAX = 25  # sentences asked per call
FLASH_BATCH = 100  # sentences per Flash call (reference labels of the test)
EXAMPLES_PER_CLASS = 3

# Reserved for the out-of-domain test (CLAUDE.md): never generated, and dropped if it slips in.
BANNED_STEMS = (
    "logíst", "paquet", "flete", "carta porte", "transporte de carga", "carga de mercanc", "autotransporte",
    "porteador", "fiscal", "tributar", "impuesto", "cfdi", "sat ", "aduan", "iva ", "contribuyente", "mercancía",
)  # fmt: skip

# key -> (name used in the prompt, sub-topics that vary the calls)
SECTORS: dict[str, tuple[str, list[str]]] = {
    "banking": ("banca", ["cuentas y tarjetas", "créditos", "inversiones y ahorro", "atención y aclaraciones"]),
    "insurance": ("seguros", ["siniestros", "contratación de pólizas", "cancelaciones y renovaciones", "agentes"]),
    "health": ("salud", ["consulta y expediente", "hospitalización", "farmacia", "protocolos de seguridad del paciente"]),
    "hr": ("recursos humanos", ["contratación", "prestaciones y licencias", "evaluación del desempeño", "conducta"]),
    "ecommerce": ("comercio electrónico", ["compras y pagos", "devoluciones", "vendedores externos", "datos personales"]),
    "telecom": ("telecomunicaciones", ["planes y contratos", "portabilidad", "fallas y soporte", "equipos en comodato"]),
    "it_security": ("tecnologías de la información y seguridad", ["accesos y contraseñas", "incidentes", "respaldos", "cambios en sistemas"]),
    "manufacturing": ("manufactura y calidad", ["control de calidad", "seguridad en planta", "mantenimiento", "auditorías internas"]),
    "real_estate": ("inmobiliario", ["arrendamiento", "compraventa", "depósitos y rentas", "entrega y devolución"]),
    "education": ("educación", ["inscripción", "evaluación", "becas", "titulación y servicio social"]),
    "gov_procedures": ("trámites de gobierno", ["licencias y permisos", "constancias", "atención ciudadana", "plazos y resoluciones"]),
    "restaurants": ("restaurantes", ["higiene y alimentos", "reservaciones", "servicio y propinas", "proveedores"]),
    "energy": ("energía", ["contratación del servicio", "medidores y lecturas", "cortes y reconexiones", "seguridad en instalaciones"]),
    "condominiums": ("condominios", ["cuotas", "áreas comunes", "asambleas", "mascotas, ruido y obras"]),
    "tourism": ("turismo y hotelería", ["reservaciones", "check-in y check-out", "cancelaciones", "tours y actividades"]),
}  # fmt: skip

CLASS_BRIEF = {
    "RULE": (
        "obligaciones, prohibiciones y permisos independientes. Incluye casos difíciles: regla con una condición "
        'como contexto ("Cuando…, el proveedor deberá…"), futuro normativo ("entregará", "serán atendidas"), '
        'permisos ("podrá"), compromisos ("se comprometen a…"), normas sobre cómo o quién fija o actualiza algo, '
        'e incisos de una lista que cuelga de una introducción de deber ("El proveedor deberá: entregar…"). '
        'Sin exclusiones explícitas (nada de "salvo" ni "excepto").'
    ),
    "CONDITION": (
        'requisitos o circunstancias para acceder a algo o para que algo aplique: "Para… se requiere…", '
        '"el solicitante debe contar con… para…", "siempre que…", "siempre y cuando…", "en caso de que… se '
        'requiere…". Incluye casos difíciles: requisitos que llevan "debe" y fragmentos de decisión '
        '("La documentación está completa"). Sin exclusiones explícitas.'
    ),
    "PROCESS": (
        "pasos, actividades o trámites (quién hace qué), normalmente en presente o infinitivo, como en un manual de "
        'procedimientos: "Recibe la solicitud y la turna…", "Registrar el trámite…". Incluye casos difíciles: '
        'competencias o responsabilidades ("Corresponde a la Dirección autorizar…", "X es responsable de…") y '
        'pasos con modificadores como "previa aprobación de…". Sin marcas de deber ("deberá") ni futuro normativo.'
    ),
    "EXCEPTION": (
        'casos en que una regla no aplica o se modifica, con una exclusión explícita ("salvo", "excepto", "a menos '
        'que", "con excepción de", "no estará obligado cuando", "no será aplicable", "no aplica"). Incluye casos '
        'difíciles: regla y excepción dentro de la misma oración ("El socio deberá…, salvo…"), y excepciones al '
        'inicio de la oración ("Salvo por…, …").'
    ),
    "OTHER": (
        'texto que no aporta reglas ni pasos: títulos, objetivos, alcances, antecedentes, definiciones ("se entiende '
        'por…"), principios abstractos, vigencia, entrada en vigor, derogaciones, publicación, referencias de flujo '
        '("Fin del procedimiento"), enunciados que solo informan una cifra y fragmentos cortos.'
    ),
}

REVIEW_GUIDE = """\
# Guía de revisión de etiquetas (prueba, a ciegas)

Abre `test_review.csv` y llena **`human_label`** en **todas** las filas con una de estas cinco clases
(no hay etiquetas de modelo a la vista; así tu criterio es independiente). Anota dudas en `notes`.

| Clase | Qué es | Ejemplo |
|---|---|---|
| **RULE** | Obligación, prohibición o permiso independiente | "El proveedor deberá entregar el comprobante al cliente." |
| **CONDITION** | Requisito o circunstancia para acceder a algo o para que algo aplique | "Para abrir una cuenta se requiere identificación oficial vigente." |
| **PROCESS** | Paso, actividad o trámite (quién hace qué) | "El analista recibe la solicitud y la turna al área de crédito." |
| **EXCEPTION** | Caso en que una regla no aplica o se modifica (exclusión explícita) | "Esta política no aplica al personal contratado por honorarios." |
| **OTHER** | Títulos, objetivos, alcances, definiciones, vigencia, referencias, cifras sueltas | "El presente manual tiene por objeto establecer los lineamientos de atención." |

**Desempate:** `EXCEPTION > CONDITION > RULE > PROCESS > OTHER`. Ante la duda entre `OTHER` y otra clase, elige la otra.

**Reglas que más se confunden**
1. Manda la cláusula principal: "Cuando X, el hotel retendrá la primera noche" es RULE; "Para inscribirse, el solicitante debe contar con promedio de 8.5" es CONDITION (requisito de acceso).
2. EXCEPTION exige una exclusión explícita ("salvo", "excepto", "a menos que", "no aplica"). "Siempre y cuando" es CONDITION.
3. En textos normativos, el futuro expresa deber ("La Procuraduría admitirá las pruebas" = RULE). Un paso en presente o infinitivo ("Recibe la solicitud", "Registrar el trámite") es PROCESS.
4. Competencias o responsabilidades ("Corresponde a la Dirección autorizar…") son PROCESS, o RULE si llevan "deberá".
5. Montos: una norma con mecanismo o responsable ("La Comisión fijará cada enero la cuota…") es RULE; un enunciado que solo informa un valor ("…se actualiza para quedar en $1,850.00") es OTHER.
6. Vigencia, entrada en vigor, derogaciones y publicación: OTHER. Principios abstractos y definiciones: OTHER (pero una lista bajo "Son obligaciones del proveedor:" es RULE en cada inciso).
7. Permisos ("podrá") y compromisos ("se comprometen a…") son RULE. Fragmentos cortados o que solo dicen una cifra: OTHER.
8. "Siempre que / siempre y cuando X, [efecto]": si la condición va al inicio y lo principal es una consecuencia, es RULE ("Siempre que el producto presente defectos de fábrica, el proveedor sustituirá el artículo."; "Siempre y cuando el pago se realice en los primeros cinco días, se aplicará una bonificación."). Es CONDITION si la condición cierra la oración como requisito de acceso ("El reembolso procede siempre que el producto se devuelva sin uso.").

9. Los nodos de decisión de un flujo (afirmaciones o preguntas que bifurcan un procedimiento, como "¿Cumple con los requisitos?" o "La documentación es correcta") son CONDITION. Las referencias de flujo sin contenido ("Inicio", "Fin", "Conector A") son OTHER.

Las filas `test_out` son de un dominio distinto al del entrenamiento; las `test_in` son todas las oraciones del capítulo 12.
"""


# ---------------------------------------------------------------------------- helpers


def labels_dir() -> Path:
    path = get_settings().data_dir / "labels"
    path.mkdir(parents=True, exist_ok=True)
    return path


def labeled_ids() -> set[str]:
    """Sentence ids that Claude already labeled (real or mined): the stable sampling keeps them."""
    out: set[str] = set()
    for name in ("claude_real_labels.jsonl", "claude_mined_labels.jsonl"):
        out |= set(JsonlCheckpoint(labels_dir() / name).load())
    return out


def load_audit() -> dict[str, dict]:
    """Label changes of the audits (`data/labels/audit_day{3,7,8,8c,8d}.jsonl`), by dataset id (`source-ordinal`).

    They are applied when the dataset is built; the Claude label files are never rewritten. An id in two audits is
    an error: each audit states the label it replaces, so two of them on one sentence would contradict."""
    out: dict[str, dict] = {}
    for name in ("audit_day3.jsonl", "audit_day7.jsonl", "audit_day8.jsonl", "audit_day8c.jsonl", "audit_day8d.jsonl"):
        path = labels_dir() / name
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            if record["id"] in out:
                raise SystemExit(f"auditoría: {record['id']} aparece en más de un archivo de auditoría")
            out[record["id"]] = record
    return out


def previous_reviews(path: Path) -> dict[str, tuple[str, str]]:
    """`human_label` and `notes` already filled in the review CSV, by id: a rebuild must never erase them."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        return {r["id"]: (r["human_label"], r["notes"]) for r in csv.DictReader(f) if r["human_label"] or r["notes"]}


@dataclass
class Unit:
    id: str
    text: str
    split: str  # train | test_in | test_out
    domain: str
    doc_id: str
    page: int
    section_ref: str | None
    ordinal: int


def stratified_by_document(
    groups: dict[str, list[Sentence]], total: int, seed: int, prefer: Collection[str] = ()
) -> list[Sentence]:
    """Up to `total` sentences, proportional to each document's size (small documents are taken whole).

    Stable (DECISIONS §4): inside a document the sentences already labeled (`prefer`, by `id`) come first and the
    rest is drawn with a generator of its own (seed + document), so adding documents only moves the quotas; it
    never reshuffles another document or domain, nor drops a label that was already paid for."""
    if sum(len(g) for g in groups.values()) <= total:
        return [s for d in sorted(groups) for s in groups[d]]
    quota: dict[str, int] = {}
    open_docs, remaining = set(groups), total
    while True:
        size = sum(len(groups[d]) for d in open_docs)
        share = {d: remaining * len(groups[d]) / size for d in open_docs}
        small = [d for d in sorted(open_docs) if len(groups[d]) <= share[d]]
        if not small:
            break
        for d in small:
            quota[d] = len(groups[d])
            remaining -= quota[d]
            open_docs.discard(d)
    base = {d: int(share[d]) for d in open_docs}
    leftover = remaining - sum(base.values())
    for d in sorted(open_docs, key=lambda d: (share[d] - base[d], d), reverse=True)[:leftover]:
        base[d] += 1
    quota.update(base)
    picked: list[Sentence] = []
    for d in sorted(groups):
        rng = random.Random(f"{seed}|{d}")
        labeled = [s for s in groups[d] if s.id in prefer]
        rest = [s for s in groups[d] if s.id not in prefer]
        take = rng.sample(labeled, quota[d]) if len(labeled) > quota[d] else labeled
        take = take + rng.sample(rest, quota[d] - len(take))
        picked += sorted(take, key=lambda s: s.ordinal)
    return picked


def plan_real(session: Session) -> tuple[list[Unit], DedupReport, dict[str, str]]:
    """The real sentences to label, in a fixed order: test_in, train (by domain), test_out."""
    units, report, names, _ = _plan(session)
    return units, report, names


def _plan(session: Session) -> tuple[list[Unit], DedupReport, dict[str, str], list[Unit]]:
    """`plan_real` plus the clean train sentences left out by the per-domain cap (the mining pool)."""
    seed = get_settings().seed
    prefer = labeled_ids()
    # corpus documents only: files uploaded through the API (no `source_id`) never enter the dataset
    docs = {d.id: d for d in session.scalars(select(Document)) if "source_id" in d.stats}

    def source(s: Sentence) -> str:
        return docs[s.document_id].stats["source_id"]

    def split_of(s: Sentence) -> str:
        return docs[s.document_id].stats["split"]

    def domain_of(s: Sentence) -> str:
        return docs[s.document_id].stats["domain"]

    everything = [s for s in session.scalars(select(Sentence).where(~Sentence.is_noise)) if s.document_id in docs]
    everything.sort(key=lambda s: (source(s), s.ordinal))
    unique, report = dedup(everything, key=lambda s: s.text, split_of=split_of, document_of=source)

    test_in = [s for s in unique if split_of(s) == "test_in"]  # all of them: no sampling
    train_pool = cap_list_units_stable([s for s in unique if split_of(s) == "train"], seed, prefer)
    test_out = cap_list_units_stable([s for s in unique if split_of(s) == "test_out"], seed, prefer)
    by_domain: dict[str, dict[str, list[Sentence]]] = defaultdict(lambda: defaultdict(list))
    for s in train_pool:
        by_domain[domain_of(s)][source(s)].append(s)
    train: list[Sentence] = []
    for domain in sorted(by_domain):
        train += stratified_by_document(by_domain[domain], REAL_CAP, seed, prefer)

    def unit(s: Sentence) -> Unit:
        return Unit(s.id, s.text, split_of(s), domain_of(s), source(s), s.page, s.section_ref, s.ordinal)

    units = [unit(s) for s in test_in + train + test_out]
    chosen = {s.id for s in train}
    leftover = [unit(s) for s in unique if split_of(s) == "train" and s.id not in chosen]
    return units, report, {d.id: d.stats["source_id"] for d in docs.values()}, leftover


def label_items(
    provider: GeminiProvider, items: list[tuple[str, str]], ckpt: JsonlCheckpoint, max_batches: int | None
) -> None:
    """Label in batches of FLASH_BATCH, saving after each one. Quota/transient failures propagate (progress is kept)."""
    for n, start in enumerate(range(0, len(items), FLASH_BATCH), start=1):
        if max_batches is not None and n > max_batches:
            print(f"--max-batches {max_batches}: me detengo; vuelve a correr para seguir")
            return
        chunk = items[start : start + FLASH_BATCH]
        try:
            done = label_batch(provider, chunk, max_batch=FLASH_BATCH)
        except MissingLabelsError as exc:  # keep what came back; the rest is asked again next run
            done = exc.partial
        ckpt.append({"key": d.id, "label": d.label.value, "garbled": d.garbled, "model": provider.model} for d in done)
        provider.runlog.write("batch")
        print(
            f"  lote {n}: {len(done)}/{len(chunk)} etiquetadas ({provider.stats.cache_hits} caché, "
            f"{provider.stats.api_calls} llamadas) {datetime.now():%H:%M:%S}",
            flush=True,
        )


class RunLog:
    """Appends to data/labels/run_log.jsonl after every batch, with the stats *since the last record*.

    Written per batch (not only at the end), so a killed run still leaves its calls on record and the
    report can just add every line up.
    """

    def __init__(self, command: str, provider: GeminiProvider) -> None:
        self.command, self.provider = command, provider
        self._stats = dict.fromkeys(provider.stats.as_dict(), 0)
        self._at = time.time()

    def write(self, status: str, detail: str = "") -> None:
        now, t = self.provider.stats.as_dict(), time.time()
        record = {
            "at": datetime.now().isoformat(timespec="seconds"),
            "command": self.command,
            "model": self.provider.model,
            "seconds": round(t - self._at, 1),
            "stats": {k: now[k] - self._stats[k] for k in now},
            "status": status,
            "detail": detail,
        }
        self._stats, self._at = now, t
        with (labels_dir() / "run_log.jsonl").open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def run_with_quota_guard(command: str, make_providers, job) -> int:
    """Run `job(*providers)`; on a spent quota or a stubborn outage, keep the progress and say how to continue."""
    providers = make_providers()
    for p in providers:
        p.runlog = RunLog(command, p)
    try:
        job(*providers)
    except QuotaExhaustedError as exc:
        local = exc.resets_at.astimezone()
        print(
            f"\nCuota diaria agotada (429 persistente). Avance guardado. Se reinicia a las 00:00 del Pacífico: "
            f"{exc.resets_at:%Y-%m-%d %H:%M %Z} = {local:%Y-%m-%d %H:%M} hora local. Vuelve a correr `{command}` "
            "después para continuar donde quedó."
        )
        for p in providers:
            p.runlog.write("quota_exhausted", f"resets_at={exc.resets_at.isoformat()}")
        return 2
    except LLMError as exc:
        print(f"\nGemini no respondió ({exc}). Avance guardado; vuelve a correr `{command}` para continuar.")
        for p in providers:
            p.runlog.write("llm_error", str(exc))
        return 1
    for p in providers:
        p.runlog.write("ok")
    return 0


# ---------------------------------------------------------------------------- flash-test (reference only)


def cmd_flash_test(max_batches: int | None) -> int:
    """Flash labels for the test sentences, in batches of 100: the reference of the MLP-vs-Gemini comparison."""
    settings = get_settings()
    units, labels = load_real_labels()
    if any(u.id not in labels for u in units):
        print(
            "Faltan etiquetas de Claude: termina `claude_label.py real` primero (la prueba se estratifica con ellas)."
        )
        return 1
    parts = assemble_real(units, labels, random.Random(settings.seed))
    items = [(r["uid"], r["text"]) for r in parts["test_in"] + parts["test_out"]]
    ckpt = JsonlCheckpoint(labels_dir() / "flash_test_labels.jsonl")
    done = {**JsonlCheckpoint(labels_dir() / "flash_real_labels.jsonl").load(), **ckpt.load()}
    pending = [it for it in items if it[0] not in done]
    print(
        f"{len(items)} oraciones de prueba; {len(items) - len(pending)} ya tienen etiqueta de Flash, {len(pending)} pendientes"
    )
    if not pending:
        return 0
    return run_with_quota_guard(
        "flash-test",
        lambda: (GeminiProvider.from_settings(settings, settings.gemini_model_label),),
        lambda provider: label_items(provider, pending, ckpt, max_batches),
    )


# ---------------------------------------------------------------------------- mined (scarce classes)

MINE_PER_DOMAIN = 150
EXCEPTION_MARKERS = re.compile(
    r"\b(salvo|excepto|a menos que|con excepci[oó]n de|no estar[aá] obligad\w*|no ser[aá] aplicable|no aplica|exceptuad\w*)\b",
    re.IGNORECASE,
)
REQUIREMENT_MARKERS = re.compile(
    r"(\bpara\b.{0,120}\b(deber[aá]n?|debe[n]?|se requiere[n]?)\b|siempre que|siempre y cuando|requisito|cumplir con)",
    re.IGNORECASE,
)


def mining_candidates() -> list[Unit]:
    """Clean, deduplicated train sentences left out by the 800-per-domain cap that carry an exception or
    requirement marker (at most MINE_PER_DOMAIN per domain, spread over documents). Fixed order."""
    with Session(create_db_engine()) as session:
        _, _, _, leftover = _plan(session)
    seed, prefer = get_settings().seed, labeled_ids()
    marked = [u for u in leftover if EXCEPTION_MARKERS.search(u.text) or REQUIREMENT_MARKERS.search(u.text)]
    out: list[Unit] = []
    for domain in sorted({u.domain for u in marked}):
        by_doc: dict[str, list[Unit]] = defaultdict(list)
        for u in marked:
            if u.domain == domain:
                by_doc[u.doc_id].append(u)
        if sum(len(g) for g in by_doc.values()) <= MINE_PER_DOMAIN:
            out += [u for d in sorted(by_doc) for u in by_doc[d]]
        else:  # same document-proportional sampling as the main plan
            picked = stratified_by_document(by_doc, MINE_PER_DOMAIN, seed, prefer)  # type: ignore[arg-type]
            out += sorted(picked, key=lambda u: (u.doc_id, u.ordinal))  # type: ignore[arg-type]
    return out


# ---------------------------------------------------------------------------- synthetic


def generation_prompt(sector_key: str, cls: str, n: int, part: int) -> str:
    name, subtopics = SECTORS[sector_key]
    subtopic = subtopics[part % len(subtopics)]
    definitions = GUIDE.split("TEXTO BASURA")[0].split("EJEMPLOS (de distintos sectores)")[0]
    return (
        "Eres un redactor de documentos normativos y operativos en español de México. Escribe oraciones "
        "sintéticas para entrenar un clasificador de oraciones.\n\n"
        f"CRITERIOS DE CLASIFICACIÓN (cada oración debe encajar con claridad en UNA clase):\n{definitions}\n"
        f"TAREA: escribe {n} oraciones de la clase {cls} en el sector «{name}», subtema «{subtopic}».\n"
        f"La clase {cls} son {CLASS_BRIEF[cls]}\n\n"
        "REQUISITOS\n"
        "- Español de México, tono de documento real (reglamento, contrato, manual, política, términos de servicio).\n"
        "- Variedad: entre 6 y 45 palabras, estructuras y arranques distintos, sujetos distintos; no repitas "
        "ninguna frase; sin numeración ni viñetas ni comillas.\n"
        "- Cerca de un tercio deben ser casos difíciles de la clase (los descritos arriba).\n"
        "- PROHIBIDO: logística, paquetería, transporte de carga, aduanas, facturación e impuestos.\n"
        '- Responde SOLO con JSON: {"sentences": ["…", "…"]}.\n'
    )


def clean_synthetic(text: str) -> str:
    text = " ".join(text.split()).strip().strip('"«»“”')
    return text


def synthetic_targets(real_train_counts: Counter) -> dict[str, int]:
    """Synthetic sentences to ask per class: enough to reach MIN_PER_CLASS in train, ~SYNTHETIC_TARGET in total."""
    deficit = {c: max(0, MIN_PER_CLASS - round(real_train_counts[c] * FOLD_TRAIN_SHARE)) for c in CLASSES}
    target = {c: max(SYNTHETIC_MIN_PER_CLASS, math.ceil(deficit[c] / KEEP_RATE)) for c in CLASSES}
    spare = SYNTHETIC_TARGET - sum(target.values())
    if spare > 0:  # the rest goes where the deficit is largest
        weight = {c: deficit[c] + 1 for c in CLASSES}
        for c in CLASSES:
            target[c] += int(spare * weight[c] / sum(weight.values()))
    return target


def load_real_labels() -> tuple[list[Unit], dict[str, dict]]:
    with Session(create_db_engine()) as session:
        units, _, _ = plan_real(session)
    # a sentence labeled as mined can later enter the stable real sample (labeled ones are preferred): same label
    mined = JsonlCheckpoint(labels_dir() / "claude_mined_labels.jsonl").load()
    return units, {**mined, **JsonlCheckpoint(labels_dir() / "claude_real_labels.jsonl").load()}


def real_train_counts(units: list[Unit], labels: dict[str, dict]) -> Counter:
    return Counter(
        labels[u.id]["label"] for u in units if u.split == "train" and u.id in labels and not labels[u.id]["garbled"]
    )


def synthetic_candidates(generated: dict[str, dict], real_texts: set[str]) -> tuple[list[dict], Counter]:
    """Generated sentences after cleaning, topic ban and deduplication (among themselves and against the real ones)."""
    seen = set(real_texts)
    kept, dropped = [], Counter()
    for key in sorted(generated):
        rec = generated[key]
        for i, raw in enumerate(rec["sentences"]):
            text = clean_synthetic(raw)
            norm = normalize_text(text)
            if not 3 <= len(text.split()) <= 90:
                dropped["length"] += 1
            elif any(stem in norm + " " for stem in BANNED_STEMS):
                dropped["banned_topic"] += 1
            elif norm in seen:
                dropped["duplicate"] += 1
            else:
                seen.add(norm)
                kept.append({"id": f"syn-{rec['sector']}-{rec['cls'].lower()}-r{rec['round']}p{rec['part']}-{i:02d}",
                             "text": text, "sector": rec["sector"], "cls": rec["cls"]})  # fmt: skip
    return kept, dropped


def all_real_texts(session: Session) -> set[str]:
    """Every sentence of the database, API uploads included: a synthetic one must not copy any of them."""
    return {normalize_text(t) for t in session.scalars(select(Sentence.text))}


def kept_by_class(cands: list[dict], syn_labels: dict[str, dict]) -> Counter:
    """Candidates that Claude labeled with the requested class and not as garbled (the consistency filter)."""
    kept: Counter = Counter()
    for c in cands:
        lab = syn_labels.get(c["id"])
        if lab and lab["label"] == c["cls"] and not lab["garbled"]:
            kept[c["cls"]] += 1
    return kept


def cmd_synthetic(round_no: int, max_batches: int | None) -> int:
    """Generate the candidates of one round with the Lite model; Claude labels them afterwards (claude_label.py)."""
    settings = get_settings()
    units, real_labels_ = load_real_labels()
    if any(u.id not in real_labels_ for u in units):
        print("Faltan etiquetas reales de Claude: los sintéticos dependen de los conteos por clase.")
        return 1
    gen_ckpt = JsonlCheckpoint(labels_dir() / "synthetic_generated.jsonl")
    syn_ckpt = JsonlCheckpoint(labels_dir() / "claude_synthetic_labels.jsonl")
    with Session(create_db_engine()) as session:
        real_texts = all_real_texts(session)
    real = real_train_counts(units, real_labels_)
    print("reales en train por clase (sin basura):", dict(real))
    if round_no == 1:
        want = synthetic_targets(real)
    else:  # later rounds only ask for what the consistency filter lost
        cands, _ = synthetic_candidates(gen_ckpt.load(), real_texts)
        syn_labels = syn_ckpt.load()
        pending = [c for c in cands if c["id"] not in syn_labels]
        if pending:
            print(
                f"Faltan {len(pending)} sintéticos por etiquetar con `claude_label.py synthetic` antes de la ronda {round_no}."
            )
            return 1
        have = kept_by_class(cands, syn_labels)
        want = {
            cls: max(0, math.ceil((MIN_PER_CLASS - round(real[cls] * FOLD_TRAIN_SHARE) - have[cls]) / KEEP_RATE))
            for cls in CLASSES
        }
        if not any(want.values()):
            print(f"Todas las clases llegan a {MIN_PER_CLASS} en train; no hace falta otra ronda.")
            return 0
    print(f"ronda {round_no}: sintéticos pedidos por clase {want}")

    def job(generator: GeminiProvider) -> None:
        generated = gen_ckpt.load()
        calls = 0
        for cls in CLASSES:
            per_sector = math.ceil(want[cls] / len(SECTORS))
            for sector in SECTORS:
                for part in range(math.ceil(per_sector / CELL_MAX)) if per_sector else []:
                    n = min(CELL_MAX, per_sector - part * CELL_MAX)
                    key = f"{round_no}|{sector}|{cls}|{part}"
                    if key in generated:
                        continue
                    if max_batches is not None and calls >= max_batches:
                        print(f"--max-batches {max_batches}: me detengo; vuelve a correr para seguir")
                        return
                    answer = generator.generate(generation_prompt(sector, cls, n, part + round_no), SyntheticBatch)
                    calls += 1
                    rec = {
                        "key": key,
                        "round": round_no,
                        "sector": sector,
                        "cls": cls,
                        "part": part,
                        "sentences": answer.sentences,
                    }
                    gen_ckpt.append([rec])
                    generator.runlog.write("batch")
                    generated[key] = rec
        cands, dropped = synthetic_candidates(gen_ckpt.load(), real_texts)
        print(f"ronda {round_no} lista: {len(cands)} candidatas (descartadas antes de etiquetar: {dict(dropped)})")
        print("Siguiente: `python scripts/claude_label.py synthetic show` y `save` en lotes de 100.")

    return run_with_quota_guard(
        "synthetic", lambda: (GeminiProvider.from_settings(settings, settings.gemini_model_generate),), job
    )


# ---------------------------------------------------------------------------- build


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")


def pick_test_out(rows: list[dict], rng: random.Random) -> list[dict]:
    """About TEST_OUT_PER_CLASS per class by Claude's label; fill up to TEST_OUT_SIZE with what is left."""
    by_label: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_label[r["label"]].append(r)
    picked: list[dict] = []
    for c in CLASSES:
        picked += rng.sample(by_label[c], min(TEST_OUT_PER_CLASS, len(by_label[c])))
    if len(picked) < TEST_OUT_SIZE:
        ids = {r["id"] for r in picked}
        rest = [r for r in rows if r["id"] not in ids]
        picked += rng.sample(rest, min(TEST_OUT_SIZE - len(picked), len(rest)))
    return sorted(picked, key=lambda r: (r["doc_id"], r["ordinal"]))


def assemble_real(units: list[Unit], labels: dict[str, dict], rng: random.Random) -> dict:
    """Real rows by split with Claude's labels: garbled ones are dropped, test_out is stratified, val is split off."""
    garbled_by_doc: Counter = Counter()
    audit, audit_changes = load_audit(), Counter()

    def audited(row_id: str, label: str) -> str:
        """The label after the day 3 audit; the audit file states the label it expects to replace."""
        change = audit.get(row_id)
        if change is None:
            return label
        # `also_seen`: labels the sentence got in a later relabeling with the current guide (same decision applies)
        if label not in (change["old"], *change.get("also_seen", [])):
            raise SystemExit(f"auditoría: {row_id} tiene {label}, la auditoría esperaba {change['old']}")
        audit_changes[(label, change["new"])] += 1
        return change["new"]

    rows: dict[str, list[dict]] = defaultdict(list)
    for u in units:
        lab = labels[u.id]
        if lab["garbled"]:
            garbled_by_doc[u.doc_id] += 1
            continue
        row_id = f"{u.doc_id}-{u.ordinal:04d}"
        rows[u.split].append(
            {
                "uid": u.id,
                "id": row_id,
                "text": u.text,
                "label": audited(row_id, lab["label"]),
                "label_source": "claude",
                "domain": u.domain,
                "doc_id": u.doc_id,
                "page": u.page,
                "section_ref": u.section_ref,
                "split": u.split,
                "ordinal": u.ordinal,
            }  # fmt: skip
        )
    test_out = pick_test_out(rows["test_out"], rng)
    train = rows["train"]
    # a mining candidate may already be labeled as a real sentence (it was in the sample before): reuse that label
    mined_labels = {**labels, **JsonlCheckpoint(labels_dir() / "claude_mined_labels.jsonl").load()}
    mined_stats: Counter = Counter()
    for u in mining_candidates():
        lab = mined_labels.get(u.id)
        if lab is None:
            mined_stats["sin_etiqueta"] += 1
        elif lab["garbled"]:
            garbled_by_doc[u.doc_id] += 1
            mined_stats["garbled"] += 1
        else:
            mined_stats[lab["label"]] += 1
            row_id = f"{u.doc_id}-{u.ordinal:04d}"
            train.append(
                {
                    "uid": u.id,
                    "id": row_id,
                    "text": u.text,
                    "label": audited(row_id, lab["label"]),
                    "label_source": "claude_mined",
                    "domain": u.domain,
                    "doc_id": u.doc_id,
                    "page": u.page,
                    "section_ref": u.section_ref,
                    "split": "train",
                    "ordinal": u.ordinal,
                }  # fmt: skip
            )
    return {
        "mined_stats": mined_stats,
        "audit_changes": audit_changes,
        "train": train,
        "test_in": rows["test_in"],
        "test_out": test_out,
        "test_out_pool": len(rows["test_out"]),
        "garbled_by_doc": garbled_by_doc,
    }


def table(header: list[str], rows: list[list]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return out + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]


def kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def confusion(pairs: list[tuple[str, str]], row_name: str, col_name: str) -> list[str]:
    """Rows = first element of each pair, columns = second."""
    counts = Counter(pairs)
    return table([f"{row_name} \\ {col_name}", *CLASSES], [[r, *[counts[(r, c)] for c in CLASSES]] for r in CLASSES])


def validation_summary() -> list[str]:
    """Claude (fresh labels) vs. Flash on the 70 validation sentences (50 new + 20 exception cases)."""
    settings = get_settings()
    mine = JsonlCheckpoint(labels_dir() / "claude_validation_labels.jsonl").load()
    flash: dict[str, str] = {}
    for stage in ("validation2", "exceptions"):
        flash.update(json.loads((settings.data_dir / stage / "gemini_labels.json").read_text(encoding="utf-8")))
    ids = sorted(mine)
    groups = {
        "50 nuevas": [i for i in ids if i.startswith("w")],
        "20 de excepción": [i for i in ids if i.startswith("x")],
        "las 70": ids,
    }
    rows = []
    for name, group in groups.items():
        a, b = [mine[i]["label"] for i in group], [flash[i] for i in group]
        agree = sum(x == y for x, y in zip(a, b, strict=True))
        rows.append([name, len(group), agree, f"{100 * agree / len(group):.1f} %", f"{kappa(a, b):.3f}"])
    return table(["conjunto", "oraciones", "acuerdos", "acuerdo Claude vs. Flash", "kappa"], rows)


def cmd_build() -> int:
    settings = get_settings()
    rng = random.Random(settings.seed)
    units, labels = load_real_labels()
    missing = [u.id for u in units if u.id not in labels]
    if missing:
        print(f"Faltan {len(missing)} etiquetas reales de Claude: termina `claude_label.py real`.")
        return 1
    with Session(create_db_engine()) as session:
        _, dup_report, source_names = plan_real(session)
        real_texts = all_real_texts(session)
    parts = assemble_real(units, labels, rng)
    train_real, test_in, test_out = parts["train"], parts["test_in"], parts["test_out"]

    # synthetic: keep only what Claude labels with the class that was asked (and not as garbled)
    generated = JsonlCheckpoint(labels_dir() / "synthetic_generated.jsonl").load()
    syn_labels = JsonlCheckpoint(labels_dir() / "claude_synthetic_labels.jsonl").load()
    cands, dropped_pre = synthetic_candidates(generated, real_texts)
    kept_syn, discarded = [], Counter()
    for c in cands:
        lab = syn_labels.get(c["id"])
        if lab is None:
            discarded[(c["cls"], "sin_etiqueta")] += 1
        elif lab["garbled"]:
            discarded[(c["cls"], "garbled")] += 1
        elif lab["label"] != c["cls"]:
            discarded[(c["cls"], f"etiquetada_{lab['label']}")] += 1
        else:
            kept_syn.append(
                {
                    "id": c["id"],
                    "text": c["text"],
                    "label": c["cls"],
                    "label_source": "synthetic",
                    "domain": c["sector"],
                    "doc_id": None,
                    "page": None,
                    "section_ref": None,
                    "split": "train",
                    "ordinal": 0,
                }  # fmt: skip
            )

    out_fields = ["id", "text", "label", "label_source", "domain", "doc_id", "page", "section_ref", "split", "fold"]
    strip = lambda rows: [{k: r.get(k) for k in out_fields} for r in rows]  # noqa: E731
    ds = settings.datasets_dir
    write_jsonl(ds / "train.jsonl", strip(train_real + kept_syn))
    write_jsonl(ds / "test_in.jsonl", strip(test_in))
    write_jsonl(ds / "test_out.jsonl", strip(test_out))

    review_dir = settings.data_dir / "review"
    review_dir.mkdir(parents=True, exist_ok=True)
    kept_reviews = previous_reviews(review_dir / "test_review.csv")  # what the owner already filled in
    lost = set(kept_reviews) - {r["id"] for r in test_in + test_out}
    if lost:
        raise SystemExit(f"{len(lost)} filas revisadas a mano ya no están en la prueba; no se sobrescribe el CSV")
    with (review_dir / "test_review.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "split", "domain", "page", "text", "human_label", "notes"])  # no model label: blind
        for r in test_in + test_out:
            human_label, notes = kept_reviews.get(r["id"], ("", ""))
            writer.writerow(
                [r["id"], r["split"], r["domain"], r["page"], " ".join(r["text"].split()), human_label, notes]
            )
    (review_dir / "REVIEW_GUIDE.md").write_text(REVIEW_GUIDE, encoding="utf-8", newline="\n")

    # ------------------------------------------------------------ report
    train_all = train_real + kept_syn
    runs = [
        json.loads(line)
        for line in (labels_dir() / "run_log.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    totals: dict[tuple, Counter] = defaultdict(Counter)
    seconds: dict[tuple, float] = defaultdict(float)
    for r in runs:
        k = (r["command"], r["model"])
        totals[k].update(r["stats"])
        seconds[k] += r["seconds"]
    flash_real = JsonlCheckpoint(labels_dir() / "flash_real_labels.jsonl").load()
    flash_test = JsonlCheckpoint(labels_dir() / "flash_test_labels.jsonl").load()
    flash_all = {**flash_real, **flash_test}

    md = ["# Reporte del dataset (paso B, maestro: Claude)", ""]
    md += ["## Validación de la guía (Claude vs. Flash, criterio ≥ 90 %)", ""] + validation_summary() + [""]
    both = [u for u in units if u.id in flash_real and not labels[u.id]["garbled"]]
    agree = sum(1 for u in both if flash_real[u.id]["label"] == labels[u.id]["label"])
    md += [
        "## Claude vs. Flash en las 350 oraciones que Flash etiquetó antes del cambio de plan",
        "",
        f"Acuerdo: {agree}/{len(both)} = {100 * agree / max(1, len(both)):.1f} % (filas = Flash, columnas = Claude; solo se reporta, no se usa para entrenar).",
        "",
    ]
    md += confusion([(flash_real[u.id]["label"], labels[u.id]["label"]) for u in both], "Flash", "Claude") + [""]
    md += ["## Duplicados quitados antes de muestrear", ""]
    md += [
        f"- Textos repetidos: {dup_report.groups}; copias quitadas: {dup_report.removed}; de train por estar en la prueba: {dup_report.removed_from_train_by_test}",
        "",
    ]
    md += table(["documento conservado", "documento de la copia quitada", "copias"],
                [[a, b, n] for (a, b), n in sorted(dup_report.by_documents.items(), key=lambda kv: -kv[1])[:12]])  # fmt: skip
    garbled_by_doc = parts["garbled_by_doc"]
    md += ["", "## Basura (garbled, excluida de train y prueba) por documento", ""]
    md += table(["documento", "garbled"], [[source_names.get(d, d), n] for d, n in sorted(garbled_by_doc.items())]) if garbled_by_doc else ["Ninguna."]  # fmt: skip
    md += ["", "## Train: oraciones por clase y origen", ""]
    md += table(["clase", "claude (real)", "claude_mined (real)", "synthetic", "total", "% real"],
                [[c, sum(1 for r in train_all if r["label"] == c and r["label_source"] == "claude"),
                  sum(1 for r in train_all if r["label"] == c and r["label_source"] == "claude_mined"),
                  sum(1 for r in train_all if r["label"] == c and r["label_source"] == "synthetic"),
                  sum(1 for r in train_all if r["label"] == c),
                  f"{100 * sum(1 for r in train_all if r['label'] == c and r['label_source'] != 'synthetic') / max(1, sum(1 for r in train_all if r['label'] == c)):.0f} %"] for c in CLASSES])  # fmt: skip
    md += [
        "",
        "Reales por clase tras minar (claude + claude_mined): "
        + str({c: sum(1 for r in train_real if r["label"] == c) for c in CLASSES}),
        "",
    ]
    changes = parts["audit_changes"]
    md += [
        "",
        "## Auditorías (`audit_day3.jsonl`, `audit_day7.jsonl`, `audit_day8.jsonl`, `audit_day8c.jsonl` y `audit_day8d.jsonl`, aplicadas al construir)",
        "",
    ]
    if changes:
        md += table(["de", "a", "oraciones"], [[a, b, n] for (a, b), n in sorted(changes.items())])
        md += ["", f"Total: {sum(changes.values())} etiquetas cambiadas; los JSONL de Claude no se reescriben."]
        net = Counter()
        for (a, b), n in changes.items():
            net[a] -= n
            net[b] += n
        md += ["", "Cambio neto por clase: " + str({c: net[c] for c in CLASSES if net[c]}), ""]
    else:
        md += ["Sin cambios.", ""]
    ms = parts["mined_stats"]
    md += [f"Minadas: {sum(ms.values())} candidatas con marcadores; etiquetadas por Claude: {dict(ms)}.", ""]
    md += [
        "## Validación cruzada",
        "",
        "Los pliegues (`fold`) los asigna `scripts/make_folds.py` después de los embeddings; ver `reports/folds_report.md`.",
        "",
    ]
    md += ["", "Por dominio (reales):", ""]
    md += table(["dominio", "claude", "claude_mined"], [[d, sum(1 for r in train_real if r["domain"] == d and r["label_source"] == "claude"), sum(1 for r in train_real if r["domain"] == d and r["label_source"] == "claude_mined")] for d in sorted({r["domain"] for r in train_real})])  # fmt: skip
    md += ["", "Por clase y dominio (reales):", ""]
    domains = sorted({r["domain"] for r in train_real})
    md += table(["clase", *domains], [[c, *[sum(1 for r in train_real if r["domain"] == d and r["label"] == c) for d in domains]] for c in CLASSES])  # fmt: skip
    md += ["", "## Sintéticos: filtro de consistencia (lo aplica Claude)", ""]
    md += [
        f"- Descartados antes de etiquetar (longitud, tema prohibido, duplicado): {dict(dropped_pre)}",
        f"- Candidatas etiquetadas por Claude: {sum(1 for x in cands if x['id'] in syn_labels)} de {len(cands)}; conservadas: {len(kept_syn)}",
        "",
    ]
    md += table(["clase pedida", "candidatas", "conservadas", "descartadas", "motivos"],
                [[c, sum(1 for x in cands if x["cls"] == c), sum(1 for r in kept_syn if r["label"] == c),
                  sum(n for (cc, _), n in discarded.items() if cc == c),
                  {m: n for (cc, m), n in discarded.items() if cc == c}] for c in CLASSES])  # fmt: skip
    md += ["", "## Prueba (etiquetas de Claude; la revisión humana a ciegas las contrastará)", ""]
    md += table(["split", *CLASSES, "total"],
                [[name, *[sum(1 for r in rows if r["label"] == c) for c in CLASSES], len(rows)]
                 for name, rows in (("test_in", test_in), ("test_out", test_out))])  # fmt: skip
    md += [
        "",
        f"`test_out` sale de {parts['test_out_pool']} oraciones sin ruido ni basura del documento SAT, estratificadas con las etiquetas de Claude (hasta {TEST_OUT_PER_CLASS} por clase; CONDITION y PROCESS tienen pocas, así que el resto se completa al azar hasta {TEST_OUT_SIZE}). `test_in` son todas las oraciones sin ruido ni basura del capítulo 12.",
        "",
    ]
    test_uids = [r["uid"] for r in test_in + test_out]
    ref = [uid for uid in test_uids if uid in flash_all]
    md += ["### Referencia de Flash en la prueba", ""]
    if ref:
        agree_t = sum(1 for uid in ref if flash_all[uid]["label"] == labels[uid]["label"])
        md += [
            f"Flash etiquetó {len(ref)} de {len(test_uids)} oraciones de la prueba; acuerdo con Claude: {agree_t}/{len(ref)} = {100 * agree_t / len(ref):.1f} %.",
            "",
        ]
    else:
        md += ["Pendiente: aún no hay cuota de Flash (`python scripts/build_dataset.py flash-test`).", ""]
    md += ["## Llamadas a Gemini (suma de todas las corridas; Claude etiqueta sin API)", ""]
    md += table(["comando", "modelo", "solicitudes", "llamadas reales", "aciertos de caché", "reintentos", "segundos"],
                [[k[0], k[1], t["requests"], t["api_calls"], t["cache_hits"], t["retries"], round(seconds[k])] for k, t in sorted(totals.items())])  # fmt: skip
    md += ["", "## Ejemplos sintéticos (3 por clase, al azar con semilla fija)", ""]
    ex_rng = random.Random(settings.seed)
    for c in CLASSES:
        pool = [r for r in kept_syn if r["label"] == c]
        md += [f"**{c}**", ""]
        md += [f"- ({r['domain']}) {r['text']}" for r in ex_rng.sample(pool, min(EXAMPLES_PER_CLASS, len(pool)))] + [""]
    report = settings.reports_dir / "dataset_report.md"
    report.write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(md))
    return 0


# ---------------------------------------------------------------------------- day 8: owner labels on train

TRAIN_REVIEW_CONDITION = 60  # most uncertain sentences involving CONDITION (the weakest class)
TRAIN_REVIEW_PER_BOUNDARY = 45  # per boundary: RULE/OTHER and RULE/PROCESS
TRAIN_REVIEW_BOUNDARIES = (("RULE", "OTHER"), ("RULE", "PROCESS"))
TRAIN_REVIEW_OOF = "mlp_lex_syn1.0.npz"  # round B drew from storage/oof/ (day 3, v1); rounds C and D use ROUND_OOF
TRAIN_REVIEW_SEEDS = (42, 43, 44)
REVIEW_ENTRY = re.compile(r"\*\*(\d+)\.\*\* `([^`]+)`.*?\nEtiqueta:[ \t]*([^\n]*)\nNota:[ \t]*([^\n]*)", re.S)


def pick_train_review(rows: list[dict], probs, excluded: Collection[str], rng: random.Random) -> list[dict]:
    """Real train sentences whose out-of-fold probabilities leave the label in doubt (smallest margin between the top
    two classes): CONDITION first, then the RULE/OTHER and RULE/PROCESS boundaries. Shuffled, so the file does not
    reveal which group a sentence belongs to. Audited sentences are left out: an id cannot be in two audits."""
    order = (-probs).argsort(axis=1)
    margin = [float(probs[i, order[i, 0]] - probs[i, order[i, 1]]) for i in range(len(rows))]
    tie = [rng.random() for _ in rows]
    top = [(CLASSES[order[i, 0]], CLASSES[order[i, 1]]) for i in range(len(rows))]
    free = [i for i, r in enumerate(rows) if r["id"] not in excluded]

    def smallest(candidates: list[int], n: int) -> list[int]:
        return sorted(candidates, key=lambda i: (margin[i], tie[i]))[:n]

    picked = smallest(
        [i for i in free if rows[i]["label"] == "CONDITION" or "CONDITION" in top[i]], TRAIN_REVIEW_CONDITION
    )
    for pair in TRAIN_REVIEW_BOUNDARIES:
        taken = set(picked)
        candidates = [i for i in free if i not in taken and rows[i]["label"] in pair and set(top[i]) == set(pair)]
        picked += smallest(candidates, TRAIN_REVIEW_PER_BOUNDARY)
    rng.shuffle(picked)
    return [rows[i] for i in picked]


def render_train_review(
    picked: list[dict],
    title: str = "# Etiquetado a mano de oraciones de entrenamiento (a ciegas)",
    intro: str | None = None,
) -> str:
    guide = REVIEW_GUIDE.replace("# Guía de revisión de etiquetas (prueba, a ciegas)", "## Guía de etiquetado", 1)
    guide = guide.replace(
        "Abre `test_review.csv` y llena **`human_label`** en **todas** las filas",
        "Llena `Etiqueta:` en **todas** las oraciones",
    )
    head = [
        title,
        "",
        intro
        or "Son oraciones de **entrenamiento** (no de la prueba) en las que la red duda. No se muestra ninguna etiqueta previa. "
        "Escribe la clase después de `Etiqueta:` (RULE, CONDITION, PROCESS, EXCEPTION u OTHER) y las dudas en `Nota:`. "
        "Al terminar, `python scripts/build_dataset.py apply-train-review` guarda tus cambios en `data/labels/audit_day8.jsonl`.",
        "",
        guide,
        "",
        "---",
        "",
    ]
    body = [
        f"**{n}.** `{r['id']}` · {r['domain']} · p. {r['page']}\n\n> {' '.join(r['text'].split())}\n\nEtiqueta: \nNota: \n"
        for n, r in enumerate(picked, 1)
    ]
    return "\n".join(head + body)


def parse_train_review(text: str, allow_empty: bool = False) -> dict[str, tuple[str, str]]:
    """id -> (label, note). Every entry must carry one of the five classes (empty ones are skipped if `allow_empty`)."""
    out: dict[str, tuple[str, str]] = {}
    for _, row_id, label, note in REVIEW_ENTRY.findall(text):
        label = label.strip().upper()
        if allow_empty and not label:
            continue
        if label not in CLASSES:
            raise SystemExit(f"{row_id}: etiqueta inválida {label!r}; usa una de {', '.join(CLASSES)}")
        out[row_id] = (label, note.strip())
    return out


def audit_from_review(
    rows_by_id: dict[str, dict], human: dict[str, tuple[str, str]], other_audits: Collection[str]
) -> list[dict]:
    """Audit records for the sentences where the owner's label differs from the current one."""
    records = []
    for row_id, (label, note) in human.items():
        if row_id not in rows_by_id:
            raise SystemExit(f"{row_id}: no es una oración real de train")
        if row_id in other_audits:
            raise SystemExit(f"{row_id}: ya está en otra auditoría")
        old = rows_by_id[row_id]["label"]
        if label != old:
            reason = "Revisión a ciegas del dueño (día 8)." + (f" {note}" if note else "")
            records.append({"id": row_id, "old": old, "new": label, "reason": reason})
    return records


def train_real_rows() -> list[dict]:
    path = get_settings().datasets_dir / "train.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [r for r in rows if r["label_source"] != "synthetic"]


def cmd_review_train() -> int:
    import numpy as np  # only this command needs it

    settings = get_settings()
    rows = train_real_rows()
    z = np.load(BACKEND_DIR / "storage" / "oof" / TRAIN_REVIEW_OOF)
    probs = np.mean([z[f"cv_{s}"] for s in TRAIN_REVIEW_SEEDS], axis=0)
    if probs.shape[0] != len(rows):
        raise SystemExit(
            f"las probabilidades fuera de muestra ({probs.shape[0]}) no cuadran con las reales de train ({len(rows)})"
        )
    picked = pick_train_review(rows, probs, set(load_audit()), random.Random(settings.seed))
    out = settings.data_dir / "review" / "train_review.md"
    out.write_text(render_train_review(picked), encoding="utf-8", newline="\n")
    print(f"{len(picked)} oraciones de train en {out}")
    return 0


def cmd_apply_train_review() -> int:
    settings = get_settings()
    src = settings.data_dir / "review" / "train_review.md"
    human = parse_train_review(src.read_text(encoding="utf-8"))
    rows_by_id = {r["id"]: r for r in train_real_rows()}
    records = audit_from_review(rows_by_id, human, set(load_audit()))
    pairs = [(rows_by_id[i]["label"], label) for i, (label, _) in human.items()]
    agreement = kappa([a for a, _ in pairs], [b for _, b in pairs])
    out = labels_dir() / "audit_day8.jsonl"
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8", newline="\n")
    report = settings.reports_dir / "day8"
    report.mkdir(parents=True, exist_ok=True)
    md = [
        "# Etiquetado del dueño sobre train (día 8)",
        "",
        f"- Oraciones etiquetadas: {len(human)}; cambian de etiqueta: {len(records)} ({100 * len(records) / len(human):.0f} %).",
        f"- Acuerdo con las etiquetas de Claude (kappa de Cohen): {agreement:.3f}.",
        "",
        *confusion(pairs, "Claude", "Dueño"),
    ]
    (report / "train_review.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(records)} cambios de {len(human)}; kappa {agreement:.3f}; guardado en {out.name}")
    print("Siguiente: build, build_embeddings.py, make_folds.py y la ronda day8 de train_nn.py")
    return 0


# ---------------------------------------------------------------------------- day 8, rounds C and D: sturdier rounds


@dataclass(frozen=True)
class Round:
    letter: str
    quotas: tuple[tuple[str, int], ...]  # (group, how many); the order is the order of selection
    repeats: int  # sentences of earlier rounds shown again: the owner's own consistency
    seed_offset: int
    interleave: bool  # groups mixed in proportion, best of each first, so ANY prefix of the file is a fair sample


ROUNDS = {
    "c": Round(
        "c",
        (
            ("control", 60),  # at random among every free sentence: an unbiased estimate of the label noise
            ("network_disagrees", 60),  # the network is sure (p >= 0.7) of another class than the label
            ("condition", 80),
            ("exception", 40),
            ("rule_other", 50),
            ("rule_process", 50),
            ("process_other", 40),
            ("standards", 40),  # the hardest domain
        ),
        30,
        3,
        False,
    ),
    # Round C found that Claude marks nominal list items (`ü ...`, `¾ ...`) as RULE and that `standards` agrees with
    # the owner in 40 % of the cases: D digs there, and gets a bigger control sample to narrow the noise interval.
    "d": Round(
        "d",
        (
            ("control", 100),
            ("standards", 100),
            ("list_items", 60),
            ("rule_to_condition_other", 100),
            ("network_disagrees", 80),
            ("condition", 60),
            ("exception", 40),
            ("process_other", 40),
            ("rule_process", 40),
        ),
        20,
        4,
        True,
    ),
}
ROUND_SURE = 0.7
ROUND_OOF = "oof_day7"  # out-of-fold probabilities of v2 (e5-large). `storage/oof/` is day 3 (v1): not this one
LIST_ITEM = re.compile(r"^\s*(?:[üÿ¾•·▪●○◦–—-]|o)\s+\S")


def round_files(letter: str) -> dict[str, Path]:
    review = get_settings().data_dir / "review"
    return {
        "review": review / f"train_review_{letter}.md",
        "groups": labels_dir() / f"review_{letter}_groups.json",
        "audit": labels_dir() / f"audit_day8{letter}.jsonl",
    }


def round_reason(letter: str) -> str:
    return f"Revisión a ciegas del dueño (día 8, ronda {letter.upper()})."


def pick_round(
    rows: list[dict], probs, excluded: Collection[str], previous: Collection[str], rng: random.Random, rnd: Round
) -> tuple[list[dict], dict[str, str]]:
    """Real train sentences for a round and the group of each. `excluded` (audited or already reviewed) are left out,
    except `rnd.repeats` drawn from `previous`, which come back as group "repeat"."""
    order = (-probs).argsort(axis=1)
    margin = [float(probs[i, order[i, 0]] - probs[i, order[i, 1]]) for i in range(len(rows))]
    tie = [rng.random() for _ in rows]
    top = [(CLASSES[order[i, 0]], CLASSES[order[i, 1]]) for i in range(len(rows))]
    sure = [float(probs[i, order[i, 0]]) for i in range(len(rows))]
    free = [i for i, r in enumerate(rows) if r["id"] not in excluded]
    taken: set[int] = set()
    chosen_by_group: dict[str, list[int]] = {}

    def take(group: str, candidates: list[int], n: int, key) -> None:
        chosen = sorted((i for i in candidates if i not in taken), key=key)[:n]
        taken.update(chosen)
        chosen_by_group[group] = chosen

    pair = lambda a, b: [i for i in free if rows[i]["label"] in (a, b) and set(top[i]) == {a, b}]  # noqa: E731
    by_margin = lambda i: (margin[i], tie[i])  # noqa: E731
    candidates = {
        "control": free,
        "network_disagrees": [i for i in free if top[i][0] != rows[i]["label"] and sure[i] >= ROUND_SURE],
        "condition": [i for i in free if rows[i]["label"] == "CONDITION" or "CONDITION" in top[i]],
        "exception": [i for i in free if rows[i]["label"] == "EXCEPTION" or "EXCEPTION" in top[i]],
        "rule_other": pair("RULE", "OTHER"),
        "rule_process": pair("RULE", "PROCESS"),
        "process_other": pair("PROCESS", "OTHER"),
        "standards": [i for i in free if rows[i]["domain"] == "standards"],
        "list_items": [i for i in free if LIST_ITEM.match(rows[i]["text"]) and rows[i]["label"] != "OTHER"],
        "rule_to_condition_other": [
            i for i in free if rows[i]["label"] == "RULE" and top[i][0] in ("CONDITION", "OTHER")
        ],
    }
    keys = {
        "control": lambda i: tie[i],
        "network_disagrees": lambda i: (-sure[i], tie[i]),
        "rule_to_condition_other": lambda i: (-sure[i], tie[i]),
    }
    for group, n in rnd.quotas:
        take(group, candidates[group], n, keys.get(group, by_margin))
    take("repeat", [i for i, r in enumerate(rows) if r["id"] in previous], rnd.repeats, lambda i: tie[i])
    if rnd.interleave:  # rank k of a group of n goes to position ~k/n: the prefix of the file holds the best of each
        scored = [
            ((k + rng.random() * 0.999) / len(ids), i) for ids in chosen_by_group.values() for k, i in enumerate(ids)
        ]
        picked = [i for _, i in sorted(scored)]
    else:
        picked = [i for ids in chosen_by_group.values() for i in ids]
        rng.shuffle(picked)
    group_of = {i: g for g, ids in chosen_by_group.items() for i in ids}
    return [rows[i] for i in picked], {rows[i]["id"]: group_of[i] for i in picked}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95 % Wilson interval for a proportion k/n."""
    if n == 0:
        return 0.0, 0.0
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centre - half, centre + half


def audit_from_round(
    rows_by_id: dict[str, dict],
    human: dict[str, tuple[str, str]],
    previous: dict[str, tuple[str, str]],
    other_audits: Collection[str],
    letter: str = "c",
) -> tuple[list[dict], list[tuple[str, str]]]:
    """Audit records for the new sentences the owner labeled differently, and (earlier label, new label) of the
    repeated ones, which never change the dataset (they already are in an audit or were confirmed)."""
    records, repeats = [], []
    for row_id, (label, note) in human.items():
        if row_id in previous:
            repeats.append((previous[row_id][0], label))
            continue
        if row_id not in rows_by_id:
            raise SystemExit(f"{row_id}: no es una oración real de train")
        if row_id in other_audits:
            raise SystemExit(f"{row_id}: ya está en otra auditoría")
        old = rows_by_id[row_id]["label"]
        if label != old:
            records.append({"id": row_id, "old": old, "new": label, "reason": f"{round_reason(letter)} {note}".strip()})
    return records, repeats


def macro_f1(truth: list[str], pred: list[str]) -> float:
    scores = []
    for c in CLASSES:
        tp = sum(1 for t, p in zip(truth, pred, strict=True) if t == c and p == c)
        fp = sum(1 for t, p in zip(truth, pred, strict=True) if t != c and p == c)
        fn = sum(1 for t, p in zip(truth, pred, strict=True) if t == c and p != c)
        if tp + fn:  # only the classes the owner actually used
            scores.append(2 * tp / (2 * tp + fp + fn) if tp else 0.0)
    return sum(scores) / len(scores) if scores else 0.0


def _oof_probs(rows: list[dict]):
    import numpy as np  # only these commands need it

    z = np.load(BACKEND_DIR / "storage" / ROUND_OOF / TRAIN_REVIEW_OOF)
    probs = np.mean([z[f"cv_{s}"] for s in TRAIN_REVIEW_SEEDS], axis=0)
    if probs.shape[0] != len(rows):
        raise SystemExit(
            f"las probabilidades fuera de muestra ({probs.shape[0]}) no cuadran con las reales de train ({len(rows)})"
        )
    return probs


def earlier_answers(letter: str) -> dict[str, tuple[str, str]]:
    """What the owner answered in round B and in the rounds before `letter`: id -> (label, note)."""
    review = get_settings().data_dir / "review"
    out = parse_train_review((review / "train_review.md").read_text(encoding="utf-8"))
    for other in ROUNDS:
        path = round_files(other)["review"]
        if other < letter and path.exists():
            out.update(parse_train_review(path.read_text(encoding="utf-8"), allow_empty=True))
    return out


def cmd_review_round(letter: str) -> int:
    settings = get_settings()
    rnd, files = ROUNDS[letter], round_files(letter)
    rows = train_real_rows()
    previous = earlier_answers(letter)
    excluded = set(load_audit()) | set(previous)
    picked, groups = pick_round(
        rows, _oof_probs(rows), excluded, set(previous), random.Random(settings.seed + rnd.seed_offset), rnd
    )
    intro = (
        f"Son {len(picked)} oraciones de **entrenamiento** (no de la prueba), a ciegas: no se muestra ninguna etiqueta previa "
        "ni el motivo por el que aparecen. Algunas son claras y otras dudosas; unas pocas ya las etiquetaste antes, "
        "etiquétalas como si fueran nuevas. Escribe la clase después de `Etiqueta:` (RULE, CONDITION, PROCESS, EXCEPTION u OTHER) "
        "y las dudas en `Nota:`. **Puedes entregarlo por partes, de arriba hacia abajo:** las que dejes vacías se saltan, y "
        "cualquier tramo del principio ya es una muestra balanceada. "
        f"Al terminar, `python scripts/build_dataset.py apply-train-review-{letter}` guarda tus cambios en `data/labels/audit_day8{letter}.jsonl`."
    )
    files["review"].write_text(
        render_train_review(picked, f"# Etiquetado a mano, ronda {letter.upper()} (a ciegas)", intro),
        encoding="utf-8",
        newline="\n",
    )
    files["groups"].write_text(json.dumps(groups, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(picked)} oraciones en {files['review']}: {dict(Counter(groups.values()))}")
    return 0


def cmd_apply_round(letter: str) -> int:
    settings = get_settings()
    rnd, files = ROUNDS[letter], round_files(letter)
    human = parse_train_review(files["review"].read_text(encoding="utf-8"), allow_empty=True)
    groups = json.loads(files["groups"].read_text(encoding="utf-8"))
    previous = earlier_answers(letter)
    rows = train_real_rows()
    audits = load_audit()
    own = {i: a for i, a in audits.items() if a["reason"].startswith(round_reason(letter))}
    # the dataset may already carry an earlier (partial) apply of this round: Claude's label is the one it replaced
    rows = [{**r, "label": own[r["id"]]["old"]} if r["id"] in own else r for r in rows]
    rows_by_id = {r["id"]: r for r in rows}
    records, repeats = audit_from_round(rows_by_id, human, previous, set(audits) - set(own), letter)
    probs = _oof_probs(rows)
    index = {r["id"]: i for i, r in enumerate(rows)}
    network = {i: CLASSES[int(probs[index[i]].argmax())] for i in human if i in index}
    files["audit"].write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8", newline="\n"
    )

    md = [
        f"# Etiquetado del dueño sobre train, ronda {letter.upper()} (día 8)",
        "",
        f"- Oraciones contestadas: {len(human)} de {len(groups)}; cambian de etiqueta: {len(records)}.",
        "- «Claude» es la etiqueta vigente en el dataset; «Red» es la predicción fuera de muestra de v2 "
        "(`storage/oof_day7`, e5-large: esa oración no estaba en el entrenamiento de su pliegue).",
        "",
        "## Por grupo de selección",
        "",
        "| Grupo | Contestadas | Acuerdo dueño-Claude | Cambian | F1 macro Claude | F1 macro red |",
        "|---|---|---|---|---|---|",
    ]
    new_ids = [i for i in human if i not in previous and i in rows_by_id]
    for group in [g for g, _ in rnd.quotas]:
        ids = [i for i in new_ids if groups.get(i) == group]
        if not ids:
            continue
        agree = sum(1 for i in ids if human[i][0] == rows_by_id[i]["label"])
        truth = [human[i][0] for i in ids]
        md.append(
            f"| {group} | {len(ids)} | {100 * agree / len(ids):.0f} % | {len(ids) - agree} | "
            f"{macro_f1(truth, [rows_by_id[i]['label'] for i in ids]):.3f} | {macro_f1(truth, [network[i] for i in ids]):.3f} |"
        )
    control = [i for i in new_ids if groups.get(i) == "control"]
    if control:
        wrong = sum(1 for i in control if human[i][0] != rows_by_id[i]["label"])
        low, high = wilson(wrong, len(control))
        md += [
            "",
            "## Ruido de etiquetas en todo train (muestra de control, al azar)",
            "",
            f"- El dueño difiere de Claude en {wrong} de {len(control)} ({100 * wrong / len(control):.1f} %; intervalo 95 %: "
            f"{100 * low:.1f}–{100 * high:.1f} %). Es la estimación sin sesgo del ruido que tiene train respecto al criterio del dueño.",
            "- Referencia: en las oraciones dudosas de la ronda B difería en el 37 %.",
        ]
    if repeats:
        agree = sum(1 for a, b in repeats if a == b)
        md += [
            "",
            "## Consistencia del propio dueño (oraciones de rondas anteriores, mostradas otra vez)",
            "",
            f"- {len(repeats)} oraciones: coincide consigo mismo en {agree} ({100 * agree / len(repeats):.0f} %); "
            f"kappa {kappa([a for a, _ in repeats], [b for _, b in repeats]):.3f}.",
            "- Si este kappa es bajo, el techo está en el criterio de las clases y no en el maestro.",
        ]
    both = [i for i in new_ids if i in network]
    if both:
        truth = [human[i][0] for i in both]
        md += [
            "",
            "## Todas las nuevas contra el criterio del dueño",
            "",
            "| Sistema | Exactitud | F1 macro |",
            "|---|---|---|",
        ]
        systems = (
            ("Claude (etiqueta vigente)", [rows_by_id[i]["label"] for i in both]),
            ("Red v2 (fuera de muestra)", [network[i] for i in both]),
        )
        for name, pred in systems:
            acc = sum(1 for t, p in zip(truth, pred, strict=True) if t == p) / len(truth)
            md.append(f"| {name} | {100 * acc:.1f} % | {macro_f1(truth, pred):.3f} |")
        md += ["", *confusion([(rows_by_id[i]["label"], human[i][0]) for i in both], "Claude", "Dueño")]
    report = settings.reports_dir / "day8"
    report.mkdir(parents=True, exist_ok=True)
    (report / f"train_review_{letter}.md").write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(records)} cambios de {len(human)} contestadas; guardado en {files['audit'].name}")
    print("Siguiente: build, make_folds.py y la ronda de train_nn.py (criterio de la ronda C)")
    return 0


# ---------------------------------------------------------------------------- main

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # the log file and the console both get UTF-8
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "command",
        choices=[
            "synthetic",
            "flash-test",
            "build",
            "review-train",
            "apply-train-review",
            "review-train-c",
            "apply-train-review-c",
            "review-train-d",
            "apply-train-review-d",
        ],
    )
    parser.add_argument("--max-batches", type=int, default=None)
    parser.add_argument("--round", type=int, default=1)
    args = parser.parse_args()
    if args.command == "flash-test":
        sys.exit(cmd_flash_test(args.max_batches))
    elif args.command == "synthetic":
        sys.exit(cmd_synthetic(args.round, args.max_batches))
    elif args.command == "review-train":
        sys.exit(cmd_review_train())
    elif args.command == "apply-train-review":
        sys.exit(cmd_apply_train_review())
    elif args.command.startswith("review-train-"):
        sys.exit(cmd_review_round(args.command[-1]))
    elif args.command.startswith("apply-train-review-"):
        sys.exit(cmd_apply_round(args.command[-1]))
    sys.exit(cmd_build())
