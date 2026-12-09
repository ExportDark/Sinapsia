"""extract_chunk: elements and relations of whole chunks, several chunks per call (DECISIONS §5-§6, §15.1).

Each chunk goes whole, one numbered sentence per line with its predicted class as a hint. The model sees short
fragment numbers (1..N), not chunk ids. Fragments missing from an answer are asked again; those still missing
are returned as `missing` so the caller can count them instead of losing the whole document."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from app.schemas.extraction import ExtractionResponse, FragmentExtraction

from .base import LLMError, LLMProvider, QuotaExhaustedError

MAX_BATCH_CHARS = 6000  # sentence text per call (~5 chunks of 800-1,200 chars)
MAX_BATCH_FRAGMENTS = 6
MAX_ROUNDS = 2  # first request + one retry for the fragments the model skipped

# Domain-neutral on purpose. Examples come from several sectors; none are about freight, parcels, transport or
# taxes (reserved for the out-of-domain test, CLAUDE.md).
GUIDE = """\
Eres un analista que convierte documentos normativos y operativos de cualquier sector (leyes, reglamentos, \
contratos, manuales de procedimientos, políticas, lineamientos) en un grafo de conocimiento. Recibirás uno o \
varios FRAGMENTOS. Cada oración viene numerada y con una pista entre corchetes: la clase que le asignó un \
clasificador automático (RULE, CONDITION, PROCESS, EXCEPTION u OTHER). La pista puede equivocarse: decide tú \
con el texto.

ELEMENTOS (nodos)
| Tipo | Qué es |
|---|---|
| RULE | Obligación, prohibición o permiso ("deberá", "no podrá", "podrá") |
| CONDITION | Requisito o circunstancia que hace aplicable algo o que se exige para acceder a algo |
| PROCESS | Paso, actividad o trámite: quién hace qué |
| EXCEPTION | Caso en que una regla o requisito no aplica o se modifica ("salvo", "excepto", "a menos que") |
| ENTITY | Actor, área, rol, sistema, documento o concepto que participa (p. ej. "Comité de ética", "solicitante", \
"expediente") |

Para cada elemento da:
- id: E1, E2, … (únicos dentro del fragmento).
- name: nombre corto y autocontenido (máx. ~10 palabras), sin artículos iniciales; que se entienda fuera del \
fragmento ("Entrega de factura al cliente", no "Entregarla").
- description: una oración que explique el elemento.
- attributes: datos concretos del texto como pares clave/valor: montos, plazos, porcentajes, umbrales, \
unidades, fechas ({"key": "plazo", "value": "30 días hábiles"}). Solo lo que diga el texto; vacío si no hay.
- quote: cita LITERAL y continua del fragmento que respalda el elemento (copia exacta, sin cambiar palabras, \
sin "…", máx. ~300 caracteres).

RELACIONES (solo entre elementos del MISMO fragmento)
| Tipo | Significado | Origen → destino permitido |
|---|---|---|
| REQUIRES | A necesita B para ocurrir | PROCESS, RULE → CONDITION, PROCESS |
| CONSTRAINS | Una regla limita algo | RULE → PROCESS, ENTITY, CONDITION |
| TRIGGERS | Una condición o evento inicia un proceso | CONDITION, PROCESS → PROCESS |
| EXCEPTION_TO | Una excepción modifica una regla o requisito | EXCEPTION → RULE, CONDITION |
| INVOLVES | Un actor EJECUTA algo o es RESPONSABLE de ello | PROCESS, RULE, EXCEPTION → ENTITY |
| PART_OF | Un elemento forma parte de otro | PROCESS → PROCESS; ENTITY → ENTITY |
| PRECEDES | Un paso va antes que otro | PROCESS → PROCESS |

Para cada relación da source y target (ids de elementos), type, explanation (una oración) y quote (cita \
LITERAL del fragmento que muestra la relación). Usa solo las combinaciones permitidas de la tabla.

ELIGE BIEN EL TIPO DE RELACIÓN
- INVOLVES solo cuando el texto dice que el actor ejecuta la actividad o responde por ella ("el jefe de área \
autoriza", "el comité resolverá"). Que un actor se mencione, reciba algo o aparezca en la misma oración NO basta.
- Si el texto indica que algo necesita un requisito ("para… se requiere…", "previo a…"), usa REQUIRES.
- Si una regla limita, prohíbe o fija un plazo o monto a una actividad o a un actor, usa CONSTRAINS.
- Si un hecho o condición inicia una actividad ("al recibirse…, se procederá a…"), usa TRIGGERS.
- Si una excepción modifica una regla o requisito ("salvo que…"), usa EXCEPTION_TO.
- Si el texto ordena pasos ("primero…, después…", "una vez…"), usa PRECEDES entre esos pasos.
- Una oración con actor y actividad suele dar DOS cosas: la relación INVOLVES con el actor y, además, la que \
describe qué exige, limita o ordena el texto. No te quedes solo con INVOLVES.

CRITERIOS
- Extrae solo lo que el texto dice; no inventes requisitos, actores ni relaciones.
- Las oraciones OTHER (títulos, objetivos, definiciones, vigencias) normalmente no generan elementos, pero sus \
montos, plazos o valores sí pueden ir como attributes del elemento al que se refieren.
- Una oración puede dar varios elementos (p. ej. una RULE y la ENTITY a la que obliga) o ninguno.
- No repitas el mismo elemento dentro de un fragmento.
- Si un fragmento no tiene nada útil, devuélvelo con listas vacías.

EJEMPLO (sector salud)
Fragmento: "[RULE] 1. El médico tratante deberá registrar el consentimiento informado en el expediente clínico. \
[EXCEPTION] 2. No se requiere consentimiento en urgencias, salvo que el paciente pueda otorgarlo."
Elementos: E1 RULE "Registro del consentimiento informado"; E2 ENTITY "Médico tratante"; E3 ENTITY \
"Expediente clínico"; E4 EXCEPTION "Urgencias sin consentimiento".
Relaciones: E1 INVOLVES E2; E1 INVOLVES E3; E4 EXCEPTION_TO E1.

EJEMPLO (sector inmobiliario)
"[CONDITION] 1. Para firmar el contrato, el arrendatario debe presentar un depósito equivalente a dos meses de \
renta." -> E1 CONDITION "Depósito para firmar el contrato" con attributes [{"key": "monto", "value": "dos meses \
de renta"}]; E2 ENTITY "Arrendatario"; E3 PROCESS "Firma del contrato de arrendamiento"; E3 REQUIRES E1.

EJEMPLO DE TIPOS DE RELACIÓN (sector educativo)
"[PROCESS] 1. El coordinador de carrera recibe la solicitud de beca y la turna al comité. [PROCESS] 2. Una vez \
turnada, el comité evalúa la solicitud. [RULE] 3. La evaluación deberá concluir en un máximo de diez días hábiles."
-> E1 PROCESS "Recepción de la solicitud de beca"; E2 PROCESS "Evaluación de la solicitud por el comité"; \
E3 RULE "Plazo de evaluación de becas" con attributes [{"key": "plazo", "value": "10 días hábiles"}]; \
E4 ENTITY "Coordinador de carrera"; E5 ENTITY "Comité de becas".
Relaciones: E1 INVOLVES E4 (el coordinador ejecuta la recepción); E2 INVOLVES E5 (el comité evalúa); \
E1 PRECEDES E2 ("una vez turnada"); E3 CONSTRAINS E2 (el plazo limita la evaluación). \
NO es INVOLVES: E3 hacia E5 solo porque el comité aparece en el texto.

EJEMPLO DE REQUISITO Y EXCEPCIÓN (sector laboral)
"[CONDITION] 1. Para solicitar vacaciones, el trabajador debe tener al menos un año de antigüedad. [EXCEPTION] 2. \
Se podrán otorgar antes del año cuando el jefe inmediato lo autorice por escrito."
-> E1 PROCESS "Solicitud de vacaciones"; E2 CONDITION "Antigüedad mínima de un año" con attributes \
[{"key": "antigüedad", "value": "un año"}]; E3 EXCEPTION "Vacaciones antes del año con autorización"; \
E4 ENTITY "Jefe inmediato".
Relaciones: E1 REQUIRES E2 (necesita la antigüedad); E3 EXCEPTION_TO E2 (la modifica); E3 INVOLVES E4 (el jefe \
autoriza por escrito).

FORMATO DE SALIDA
Responde SOLO con JSON: {"fragments": [{"fragment": <número>, "elements": [...], "relations": [...]}, ...]} \
con una entrada por CADA fragmento recibido, usando su mismo número. No omitas ninguno.
"""


@dataclass
class ChunkInput:
    """A chunk to extract: the caller's id and its sentences as `(predicted class, text)` pairs."""

    key: str
    sentences: list[tuple[str, str]]
    section_title: str | None = None

    @property
    def size(self) -> int:
        return sum(len(text) for _, text in self.sentences)


@dataclass
class ExtractionResult:
    by_chunk: dict[str, FragmentExtraction] = field(default_factory=dict)
    missing: list[str] = field(default_factory=list)  # chunks the model never answered
    requests: int = 0
    splits: int = 0  # batches the model could not answer validly, asked again in halves
    unknown_fragments: int = 0  # answered fragment numbers the batch did not have (dropped)
    error: LLMError | None = None  # the first error the model gave in this batch, if any


def build_prompt(fragments: Sequence[tuple[int, ChunkInput]]) -> str:
    parts = [GUIDE, "\nFRAGMENTOS"]
    for number, chunk in fragments:
        header = f"\n### FRAGMENTO {number}"
        if chunk.section_title:
            header += f" (sección: {' '.join(chunk.section_title.split())})"
        lines = [f"[{label}] {i}. {' '.join(text.split())}" for i, (label, text) in enumerate(chunk.sentences, 1)]
        parts.append(header + "\n" + "\n".join(lines))
    return "\n".join(parts) + "\n"


def make_batches(
    chunks: Sequence[ChunkInput], max_chars: int = MAX_BATCH_CHARS, max_fragments: int = MAX_BATCH_FRAGMENTS
) -> list[list[ChunkInput]]:
    """Consecutive chunks grouped until the character or fragment budget is reached (a big chunk goes alone)."""
    batches: list[list[ChunkInput]] = []
    current: list[ChunkInput] = []
    size = 0
    for chunk in chunks:
        if current and (size + chunk.size > max_chars or len(current) >= max_fragments):
            batches.append(current)
            current, size = [], 0
        current.append(chunk)
        size += chunk.size
    if current:
        batches.append(current)
    return batches


def extract_batch(provider: LLMProvider, chunks: Sequence[ChunkInput]) -> ExtractionResult:
    """One batch: ask, keep the answered fragments, ask again for the skipped ones (up to MAX_ROUNDS)."""
    keys = [c.key for c in chunks]
    if len(set(keys)) != len(keys):
        raise ValueError("chunk keys must be unique")
    result = ExtractionResult()
    pending = list(chunks)
    for _ in range(MAX_ROUNDS):
        numbered = dict(enumerate(pending, start=1))
        try:
            answer = provider.generate(build_prompt(list(numbered.items())), ExtractionResponse)
        except QuotaExhaustedError:
            raise  # the daily limit: the caller stops the document, the cache keeps what was answered
        except LLMError as exc:
            result.error = result.error or exc
            # an answer that never validates (cut off at the output limit, bad JSON) usually repeats for the same
            # prompt: ask for half of the fragments at a time; a single fragment that fails is left as missing
            if len(pending) == 1:
                break
            result.splits += 1
            middle = len(pending) // 2
            for half in (pending[:middle], pending[middle:]):
                part = extract_batch(provider, half)
                result.by_chunk.update(part.by_chunk)
                result.requests += part.requests
                result.splits += part.splits
                result.unknown_fragments += part.unknown_fragments
                result.error = result.error or part.error
            pending = [c for c in pending if c.key not in result.by_chunk]
            break
        result.requests += 1
        for fragment in answer.fragments:
            chunk = numbered.get(fragment.fragment)
            if chunk is None:
                result.unknown_fragments += 1
            elif chunk.key not in result.by_chunk:
                result.by_chunk[chunk.key] = fragment
        pending = [c for c in pending if c.key not in result.by_chunk]
        if not pending:
            break
    result.missing = [c.key for c in pending]
    return result


def extract_chunks(provider: LLMProvider, chunks: Sequence[ChunkInput], **batch_limits) -> ExtractionResult:
    """Extract every chunk, batched; quota errors propagate (the cache keeps what was already answered)."""
    total = ExtractionResult()
    for batch in make_batches(chunks, **batch_limits):
        part = extract_batch(provider, batch)
        total.by_chunk.update(part.by_chunk)
        total.missing.extend(part.missing)
        total.requests += part.requests
        total.splits += part.splits
        total.unknown_fragments += part.unknown_fragments
        total.error = total.error or part.error
    return total
