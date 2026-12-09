"""relate_pair: the LLM decides whether two nodes from different chunks are related (DECISIONS §7).

Similarity only proposes the pair; the model decides, and must quote both sides. Several pairs per call; pairs
missing from the answer count as "not related" (nothing is created without the model saying so)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.schemas.relating import PairDecision, RelatePairsResponse

from .base import LLMProvider

MAX_BATCH_PAIRS = 15

# Domain-neutral; no freight, parcels, transport or tax examples (CLAUDE.md).
GUIDE = """\
Eres un analista que completa un grafo de conocimiento construido a partir de documentos normativos y \
operativos de cualquier sector. Recibirás PARES de elementos (A y B) que vienen de partes distintas del mismo \
documento. Para cada par decide si el texto establece una relación directa entre ellos.

Tipos de relación y combinaciones permitidas (origen → destino):
| Tipo | Significado | Origen → destino |
|---|---|---|
| REQUIRES | El origen necesita al destino para ocurrir | PROCESS, RULE → CONDITION, PROCESS |
| CONSTRAINS | Una regla limita algo | RULE → PROCESS, ENTITY, CONDITION |
| TRIGGERS | Una condición o evento inicia un proceso | CONDITION, PROCESS → PROCESS |
| EXCEPTION_TO | Una excepción modifica una regla o requisito | EXCEPTION → RULE, CONDITION |
| INVOLVES | Algo involucra a un actor | PROCESS, RULE, EXCEPTION → ENTITY |
| PART_OF | Un elemento forma parte de otro | PROCESS → PROCESS; ENTITY → ENTITY |
| PRECEDES | Un paso va antes que otro | PROCESS → PROCESS |

Criterios:
- Parecerse o tratar del mismo tema NO basta. Solo marca related=true si los textos muestran la relación \
(por ejemplo, la excepción menciona la regla que modifica, o el paso dice que sigue a otro).
- direction: A_TO_B si A es el origen; B_TO_A si B es el origen. Respeta la tabla.
- quote_a y quote_b: citas LITERALES y continuas del contexto de A y del contexto de B que respaldan la \
relación (copia exacta, sin "…", máx. ~300 caracteres cada una).
- explanation: una oración.
- Si no hay relación: related=false y deja lo demás vacío.

Ejemplo (sector bancario): A = EXCEPTION "Clientes con nómina exentos de comisión" (contexto: "Los clientes \
con nómina no pagarán la comisión por manejo de cuenta."); B = RULE "Cobro de comisión mensual" (contexto: \
"El banco cobrará una comisión mensual de $150.00 por manejo de cuenta."). → related=true, type=EXCEPTION_TO, \
direction=A_TO_B.

FORMATO DE SALIDA
Responde SOLO con JSON: {"pairs": [{"pair": <número>, "related": <true|false>, "type": "<TIPO>", \
"direction": "A_TO_B"|"B_TO_A", "explanation": "...", "quote_a": "...", "quote_b": "..."}]} \
con una entrada por CADA par recibido, usando su mismo número.
"""

# Same table and format, for a CONDITION node that the extraction left without relations (same chunk, not apart).
CONDITION_GUIDE = GUIDE.replace(
    "que vienen de partes distintas del mismo documento", "que vienen de la MISMA parte del documento"
).replace(
    "Criterios:\n",
    "Criterios:\n- Uno de los dos elementos es una CONDICIÓN que quedó sin relaciones. Una condición suele ser un "
    "requisito de un proceso o una regla (REQUIRES: el proceso o la regla la necesita) o lo que inicia un proceso "
    "(TRIGGERS). Márcalo solo si el texto lo dice.\n",
)
assert CONDITION_GUIDE != GUIDE


# Same table and format, for pairs of non-ENTITY nodes of the same chunk (steps of a procedure, rules over steps).
STRUCTURE_GUIDE = (
    GUIDE.replace("que vienen de partes distintas del mismo documento", "que vienen de la MISMA parte del documento")
    .replace(
        "Criterios:\n",
        "Criterios:\n- Busca la relación más ESPECÍFICA que el texto respalde: entre pasos, PRECEDES (uno va antes que otro) o "
        "TRIGGERS (uno inicia al otro); entre un proceso o regla y lo que necesita, REQUIRES; entre una regla y lo que "
        "limita, CONSTRAINS. PART_OF solo si uno es una sub-actividad del otro.\n"
        "- Si el texto describe pasos o etapas de un mismo procedimiento (con «después», «una vez que», «al terminar», "
        "«posteriormente» o simplemente en secuencia), marca PRECEDES o TRIGGERS: no hace falta que el texto diga "
        "«precede». Si ambas citas existen y respaldan la relación, prefiérela a related=false.\n",
    )
    .replace(
        "FORMATO DE SALIDA",
        'Ejemplo (sector salud): A = PROCESS "Registro del paciente" (contexto: "La recepción registra al paciente al '
        'llegar."); B = PROCESS "Valoración médica" (contexto: "Una vez registrado, el médico realiza la valoración."). '
        "→ related=true, type=PRECEDES, direction=A_TO_B.\n\nFORMATO DE SALIDA",
    )
)
assert STRUCTURE_GUIDE != GUIDE


@dataclass
class NodeSide:
    node_id: str
    type: str
    name: str
    description: str
    context: str  # sentences of its chunk around the evidence


@dataclass
class PairInput:
    a: NodeSide
    b: NodeSide


def _side(label: str, side: NodeSide) -> str:
    desc = f" — {' '.join(side.description.split())}" if side.description else ""
    return f'{label} = {side.type} "{side.name}"{desc}\n   contexto {label}: "{" ".join(side.context.split())}"'


def build_prompt(pairs: Sequence[tuple[int, PairInput]], guide: str = GUIDE) -> str:
    blocks = [f"### PAR {n}\n{_side('A', p.a)}\n{_side('B', p.b)}" for n, p in pairs]
    return guide + "\nPARES\n" + "\n\n".join(blocks) + "\n"


def relate_pairs(
    provider: LLMProvider, pairs: Sequence[PairInput], max_batch: int = MAX_BATCH_PAIRS, guide: str = GUIDE
) -> tuple[list[tuple[PairInput, PairDecision]], int]:
    """Decisions for the pairs the model marked as related, and the number of requests made."""
    related: list[tuple[PairInput, PairDecision]] = []
    requests = 0
    for start in range(0, len(pairs), max_batch):
        numbered = dict(enumerate(pairs[start : start + max_batch], start=1))
        answer = provider.generate(build_prompt(list(numbered.items()), guide), RelatePairsResponse)
        requests += 1
        seen: set[int] = set()
        for decision in answer.pairs:
            if decision.pair in numbered and decision.pair not in seen and decision.related and decision.type:
                seen.add(decision.pair)
                related.append((numbered[decision.pair], decision))
    return related, requests
