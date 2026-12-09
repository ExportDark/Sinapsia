"""answer_question: answer only from the retrieved context, marking each fact with the number of its fragment
([1], [2]); the documents and pages travel apart, in `references` (DECISIONS §8)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from app.schemas.answer import AnswerResponse

from .base import LLMProvider

GUIDE = """\
Eres el asistente de Sinapsia. Respondes preguntas sobre documentos normativos y operativos usando SOLO el \
CONTEXTO que se te da (fragmentos de los documentos y elementos de un grafo de conocimiento extraído de ellos). \
No uses conocimiento externo ni supongas lo que el texto no dice.

Reglas:
- Responde en español, claro y breve (máximo ~5 oraciones o una lista corta).
- NUNCA escribas nombres de documentos, archivos ni páginas en la respuesta. Después de cada dato pon solo el \
número del fragmento de donde sale, entre corchetes: [1], [2] o [1, 3].
- En citations incluye, para cada fragmento que usaste, su número y una cita LITERAL y continua de ese \
fragmento que respalde la respuesta (copia exacta, sin "…", CORTA: una sola frase, máx. ~160 caracteres).
- Si el contexto no permite responder, responde que no encontraste evidencia en los documentos, con \
has_evidence=false y citations vacía. No inventes.

FORMATO DE SALIDA
Responde SOLO con JSON: {"answer": "...", "has_evidence": <true|false>, "citations": [{"fragment": <número>, \
"quote": "..."}]}
"""


@dataclass
class ContextFragment:
    document_title: str
    page_start: int
    page_end: int
    text: str


def pages_label(page_start: int, page_end: int) -> str:
    return f"p. {page_start}" if page_start == page_end else f"pp. {page_start}-{page_end}"


def build_prompt(question: str, fragments: Sequence[ContextFragment], graph_lines: Sequence[str]) -> str:
    parts = [GUIDE, "\nCONTEXTO: FRAGMENTOS"]
    for n, f in enumerate(fragments, start=1):
        header = f"### FRAGMENTO {n} [{f.document_title}, {pages_label(f.page_start, f.page_end)}]"
        parts.append(f"{header}\n{' '.join(f.text.split())}")
    if graph_lines:
        parts.append("\nCONTEXTO: GRAFO (elementos y relaciones extraídos; pueden ayudar a ordenar la respuesta)")
        parts.extend(f"- {line}" for line in graph_lines)
    parts.append(f"\nPREGUNTA\n{' '.join(question.split())}")
    return "\n".join(parts) + "\n"


def answer_question(
    provider: LLMProvider, question: str, fragments: Sequence[ContextFragment], graph_lines: Sequence[str]
) -> AnswerResponse:
    return provider.generate(build_prompt(question, fragments, graph_lines), AnswerResponse)
