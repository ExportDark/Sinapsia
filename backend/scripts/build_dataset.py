"""Dataset builder (ROADMAP day 2, step B; DECISIONS §3, §4 and §5).

Usage (from backend/):
    python scripts/build_dataset.py label       # real sentences (train, test_in, test_out) with GEMINI_MODEL_LABEL
    python scripts/build_dataset.py synthetic   # generate (GEMINI_MODEL_GENERATE), label (LABEL), keep consistent ones
    python scripts/build_dataset.py build       # datasets/*.jsonl, review CSV and guide, reports/dataset_report.md

`label` and `synthetic` save their progress after every batch (data/labels/*.jsonl). If the daily
quota runs out (persistent 429) they stop, say when it resets, and the next run continues where it
stopped. Add `--max-batches N` to cap the calls of one run.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
import time
import warnings
from collections import Counter, defaultdict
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
from app.services.ai.llm.labeling import GUIDE, MAX_BATCH, MissingLabelsError, label_batch  # noqa: E402
from app.services.ingestion.dedup import DedupReport, dedup, normalize_text  # noqa: E402
from app.services.ingestion.sampling import cap_list_units  # noqa: E402

CLASSES = [label.value for label in Label]
REAL_CAP = 800  # real sentences per domain (DECISIONS §4)
VAL_SHARE = 0.15
MIN_PER_CLASS = 300  # in train, real + synthetic
TEST_OUT_SIZE = 100
TEST_OUT_PER_CLASS = 20
SYNTHETIC_TARGET = 1500
SYNTHETIC_MIN_PER_CLASS = 150  # every class gets some synthetic variety
KEEP_RATE = 0.75  # expected share of synthetic sentences that survive the consistency filter
CELL_MAX = 25  # sentences asked per call
MAX_ROUNDS = 3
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
# Guía de revisión de etiquetas (prueba)

Abre `test_review.csv` y llena **`human_label`** solo donde **no** estés de acuerdo con `gemini_label` (si
estás de acuerdo, déjala vacía). Usa una de estas cinco clases y anota dudas en `notes`.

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

Las filas de `test_out` son de un dominio distinto al del entrenamiento; las de `test_in` son todas las oraciones del capítulo 12.
"""


# ---------------------------------------------------------------------------- helpers


def labels_dir() -> Path:
    path = get_settings().data_dir / "labels"
    path.mkdir(parents=True, exist_ok=True)
    return path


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


def stratified_by_document(groups: dict[str, list[Sentence]], total: int, rng: random.Random) -> list[Sentence]:
    """Up to `total` sentences, proportional to each document's size (small documents are taken whole)."""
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
        picked += sorted(rng.sample(groups[d], quota[d]), key=lambda s: s.ordinal)
    return picked


def plan_real(session: Session) -> tuple[list[Unit], DedupReport, dict[str, str]]:
    """The real sentences to label, in a fixed order: test_in, train (by domain), test_out."""
    rng = random.Random(get_settings().seed)
    docs = {d.id: d for d in session.scalars(select(Document))}

    def source(s: Sentence) -> str:
        return docs[s.document_id].stats["source_id"]

    def split_of(s: Sentence) -> str:
        return docs[s.document_id].stats["split"]

    def domain_of(s: Sentence) -> str:
        return docs[s.document_id].stats["domain"]

    everything = list(session.scalars(select(Sentence).where(~Sentence.is_noise)))
    everything.sort(key=lambda s: (source(s), s.ordinal))
    unique, report = dedup(everything, key=lambda s: s.text, split_of=split_of, document_of=source)

    test_in = [s for s in unique if split_of(s) == "test_in"]  # all of them: no sampling
    train_pool = cap_list_units([s for s in unique if split_of(s) == "train"], rng)
    test_out = cap_list_units([s for s in unique if split_of(s) == "test_out"], rng)
    by_domain: dict[str, dict[str, list[Sentence]]] = defaultdict(lambda: defaultdict(list))
    for s in train_pool:
        by_domain[domain_of(s)][source(s)].append(s)
    train: list[Sentence] = []
    for domain in sorted(by_domain):
        train += stratified_by_document(by_domain[domain], REAL_CAP, rng)

    def unit(s: Sentence) -> Unit:
        return Unit(s.id, s.text, split_of(s), domain_of(s), source(s), s.page, s.section_ref, s.ordinal)

    units = [unit(s) for s in test_in + train + test_out]
    return units, report, {d.id: d.stats["source_id"] for d in docs.values()}


def label_items(
    provider: GeminiProvider, items: list[tuple[str, str]], ckpt: JsonlCheckpoint, max_batches: int | None
) -> None:
    """Label in batches of ~50, saving after each one. Quota/transient failures propagate (progress is kept)."""
    for n, start in enumerate(range(0, len(items), MAX_BATCH), start=1):
        if max_batches is not None and n > max_batches:
            print(f"--max-batches {max_batches}: me detengo; vuelve a correr para seguir")
            return
        chunk = items[start : start + MAX_BATCH]
        try:
            done = label_batch(provider, chunk)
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


# ---------------------------------------------------------------------------- label


def cmd_label(max_batches: int | None) -> int:
    settings = get_settings()
    with Session(create_db_engine()) as session:
        units, report, _ = plan_real(session)
    ckpt = JsonlCheckpoint(labels_dir() / "flash_real_labels.jsonl")
    done = ckpt.load()
    pending = [(u.id, u.text) for u in units if u.id not in done]
    print(
        f"{len(units)} oraciones reales planeadas ({Counter(u.split for u in units)}); "
        f"duplicados quitados: {report.removed}; {len(done)} ya etiquetadas, {len(pending)} pendientes"
    )
    if not pending:
        return 0
    return run_with_quota_guard(
        "label",
        lambda: (GeminiProvider.from_settings(settings, settings.gemini_model_label),),
        lambda provider: label_items(provider, pending, ckpt, max_batches),
    )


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
    deficit = {c: max(0, MIN_PER_CLASS - round(real_train_counts[c] * (1 - VAL_SHARE))) for c in CLASSES}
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
    return units, JsonlCheckpoint(labels_dir() / "flash_real_labels.jsonl").load()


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
    return {normalize_text(t) for t in session.scalars(select(Sentence.text))}


def cmd_synthetic(max_batches: int | None) -> int:
    settings = get_settings()
    units, real_labels = load_real_labels()
    missing = [u.id for u in units if u.id not in real_labels]
    if missing:
        print(
            f"Faltan {len(missing)} etiquetas reales: corre `label` primero (los sintéticos dependen de los conteos)."
        )
        return 1
    gen_ckpt = JsonlCheckpoint(labels_dir() / "synthetic_generated.jsonl")
    lab_ckpt = JsonlCheckpoint(labels_dir() / "synthetic_labels.jsonl")
    with Session(create_db_engine()) as session:
        real_texts = all_real_texts(session)

    def job(generator: GeminiProvider, labeler: GeminiProvider) -> None:
        real = real_train_counts(units, real_labels)
        print("reales en train por clase:", dict(real))
        want = synthetic_targets(real)
        calls = 0
        for rnd in range(1, MAX_ROUNDS + 1):
            generated = gen_ckpt.load()
            if rnd > 1:  # round 1 asks for `want`; later rounds only for what the consistency filter lost
                have = Counter()
                cands, _ = synthetic_candidates(generated, real_texts)
                labels = lab_ckpt.load()
                for c in cands:
                    lab = labels.get(c["id"])
                    if lab and lab["label"] == c["cls"] and not lab["garbled"]:
                        have[c["cls"]] += 1
                want = {
                    cls: max(0, math.ceil((MIN_PER_CLASS - round(real[cls] * (1 - VAL_SHARE)) - have[cls]) / KEEP_RATE))
                    for cls in CLASSES
                }
                if not any(want.values()):
                    print(f"ronda {rnd}: todas las clases llegan a {MIN_PER_CLASS} en train")
                    break
            print(f"ronda {rnd}: sintéticos pedidos por clase {want}")
            for cls in CLASSES:
                per_sector = math.ceil(want[cls] / len(SECTORS))
                for sector in SECTORS:
                    for part in range(math.ceil(per_sector / CELL_MAX)) if per_sector else []:
                        n = min(CELL_MAX, per_sector - part * CELL_MAX)
                        key = f"{rnd}|{sector}|{cls}|{part}"
                        if key in generated:
                            continue
                        if max_batches is not None and calls >= max_batches:
                            print(f"--max-batches {max_batches}: me detengo; vuelve a correr para seguir")
                            return
                        answer = generator.generate(generation_prompt(sector, cls, n, part + rnd), SyntheticBatch)
                        calls += 1
                        rec = {
                            "key": key,
                            "round": rnd,
                            "sector": sector,
                            "cls": cls,
                            "part": part,
                            "sentences": answer.sentences,
                        }
                        gen_ckpt.append([rec])
                        generator.runlog.write("batch")
                        generated[key] = rec
            cands, _ = synthetic_candidates(gen_ckpt.load(), real_texts)
            labels = lab_ckpt.load()
            todo = [(c["id"], c["text"]) for c in cands if c["id"] not in labels]
            print(f"ronda {rnd}: {len(cands)} candidatas, {len(todo)} por etiquetar con {labeler.model}")
            label_items(labeler, todo, lab_ckpt, max_batches)
            if max_batches is not None:
                return

    return run_with_quota_guard(
        "synthetic",
        lambda: (
            GeminiProvider.from_settings(settings, settings.gemini_model_generate),
            GeminiProvider.from_settings(settings, settings.gemini_model_label),
        ),
        job,
    )


# ---------------------------------------------------------------------------- build


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")


def pick_test_out(rows: list[dict], rng: random.Random) -> list[dict]:
    """About TEST_OUT_PER_CLASS per class by Gemini's label; fill up to TEST_OUT_SIZE with what is left."""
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


def split_validation(rows: list[dict], rng: random.Random) -> None:
    """15 % of the real train sentences, stratified by class, become `val` (in place)."""
    by_label: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_label[r["label"]].append(r)
    for c in CLASSES:
        group = by_label[c]
        for r in rng.sample(group, round(len(group) * VAL_SHARE)):
            r["split"] = "val"


def table(header: list[str], rows: list[list]) -> list[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return out + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]


def cmd_build() -> int:
    settings = get_settings()
    rng = random.Random(settings.seed)
    units, labels = load_real_labels()
    missing = [u.id for u in units if u.id not in labels]
    if missing:
        print(f"Faltan {len(missing)} etiquetas reales: corre `label` hasta terminar.")
        return 1
    with Session(create_db_engine()) as session:
        _, dup_report, source_names = plan_real(session)
        real_texts = all_real_texts(session)

    garbled_by_doc: Counter = Counter()
    real_rows: dict[str, list[dict]] = defaultdict(list)
    for u in units:
        lab = labels[u.id]
        if lab["garbled"]:
            garbled_by_doc[u.doc_id] += 1
            continue
        real_rows[u.split].append(
            {
                "id": f"{u.doc_id}-{u.ordinal:04d}",
                "text": u.text,
                "label": lab["label"],
                "label_source": "gemini",
                "domain": u.domain,
                "doc_id": u.doc_id,
                "page": u.page,
                "section_ref": u.section_ref,
                "split": u.split,
                "ordinal": u.ordinal,
            }  # fmt: skip
        )
    train_real, test_in = real_rows["train"], real_rows["test_in"]
    test_out = pick_test_out(real_rows["test_out"], rng)
    split_validation(train_real, rng)

    # synthetic: keep only what Gemini (label model) labels with the class that was asked
    generated = JsonlCheckpoint(labels_dir() / "synthetic_generated.jsonl").load()
    syn_labels = JsonlCheckpoint(labels_dir() / "synthetic_labels.jsonl").load()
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

    out_fields = ["id", "text", "label", "label_source", "domain", "doc_id", "page", "section_ref", "split"]
    strip = lambda rows: [{k: r[k] for k in out_fields} for r in rows]  # noqa: E731
    ds = settings.datasets_dir
    write_jsonl(ds / "train.jsonl", strip(train_real + kept_syn))
    write_jsonl(ds / "test_in.jsonl", strip(test_in))
    write_jsonl(ds / "test_out.jsonl", strip(test_out))

    review_dir = settings.data_dir / "review"
    review_dir.mkdir(parents=True, exist_ok=True)
    with (review_dir / "test_review.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "split", "domain", "page", "text", "gemini_label", "human_label", "notes"])
        for r in test_in + test_out:
            writer.writerow(
                [r["id"], r["split"], r["domain"], r["page"], " ".join(r["text"].split()), r["label"], "", ""]
            )
    (review_dir / "REVIEW_GUIDE.md").write_text(REVIEW_GUIDE, encoding="utf-8", newline="\n")

    # ------------------------------------------------------------ report
    train_all = train_real + kept_syn
    train_only = [r for r in train_all if r["split"] == "train"]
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
    md = ["# Reporte del dataset (paso B)", ""]
    md += ["## Duplicados quitados antes de muestrear", ""]
    md += [
        f"- Textos repetidos: {dup_report.groups}; copias quitadas: {dup_report.removed}; de train por estar en la prueba: {dup_report.removed_from_train_by_test}",
        "",
    ]
    md += table(["documento conservado", "documento de la copia quitada", "copias"],
                [[a, b, n] for (a, b), n in sorted(dup_report.by_documents.items(), key=lambda kv: -kv[1])[:12]])  # fmt: skip
    md += ["", "## Garbled (excluidas) por documento", ""]
    md += table(["documento", "garbled"], [[source_names.get(d, d), n] for d, n in sorted(garbled_by_doc.items())]) if garbled_by_doc else ["Ninguna."]  # fmt: skip
    md += ["", "## Train: oraciones por clase y origen (split `train`; la validación va aparte)", ""]
    md += table(["clase", "gemini (real)", "synthetic", "total", "val (real)"],
                [[c, sum(1 for r in train_only if r["label"] == c and r["label_source"] == "gemini"),
                  sum(1 for r in train_only if r["label"] == c and r["label_source"] == "synthetic"),
                  sum(1 for r in train_only if r["label"] == c),
                  sum(1 for r in train_all if r["split"] == "val" and r["label"] == c)] for c in CLASSES])  # fmt: skip
    md += ["", "Por dominio (reales):", ""]
    md += table(["dominio", "train", "val"], [[d, sum(1 for r in train_real if r["domain"] == d and r["split"] == "train"), sum(1 for r in train_real if r["domain"] == d and r["split"] == "val")] for d in sorted({r["domain"] for r in train_real})])  # fmt: skip
    md += ["", "## Sintéticos: filtro de consistencia", ""]
    md += [
        f"- Descartados antes de etiquetar: {dict(dropped_pre)}",
        f"- Candidatas etiquetadas: {len(cands)}; conservadas: {len(kept_syn)}",
        "",
    ]
    md += table(["clase pedida", "pedidas", "conservadas", "descartadas", "motivos"],
                [[c, sum(1 for x in cands if x["cls"] == c), sum(1 for r in kept_syn if r["label"] == c),
                  sum(n for (cc, _), n in discarded.items() if cc == c),
                  {m: n for (cc, m), n in discarded.items() if cc == c}] for c in CLASSES])  # fmt: skip
    md += ["", "## Prueba", ""]
    md += table(["split", *CLASSES, "total"],
                [[name, *[sum(1 for r in rows if r["label"] == c) for c in CLASSES], len(rows)]
                 for name, rows in (("test_in", test_in), ("test_out", test_out))])  # fmt: skip
    md += [
        "",
        f"`test_out` sale de {len(real_rows['test_out'])} oraciones etiquetadas; test_in: todas las sin ruido y sin basura de residencia profesional.",
        "",
    ]
    md += ["## Llamadas a Gemini (suma de todas las corridas)", ""]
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


# ---------------------------------------------------------------------------- main

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # the log file and the console both get UTF-8
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["label", "synthetic", "build"])
    parser.add_argument("--max-batches", type=int, default=None)
    args = parser.parse_args()
    if args.command == "label":
        sys.exit(cmd_label(args.max_batches))
    elif args.command == "synthetic":
        sys.exit(cmd_synthetic(args.max_batches))
    sys.exit(cmd_build())
