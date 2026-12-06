"""RAG (DECISIONS §8): "query: <question>" -> top-k chunks in Chroma + their nodes and 1-hop neighbors -> the LLM
answers only from that context, citing [documento, p. N].

Every citation is verified against its chunk (like the evidences of the graph). An answer without a single
verified citation is replaced by "no evidence": every answer the user sees carries a reference (§12)."""

from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Chunk, Document, Evidence, Node, Relation, Sentence
from app.services.ai.embeddings.e5 import QUERY_PREFIX
from app.services.ai.knowledge.evidence import quote_page, verify_quote
from app.services.ai.llm.answering import ContextFragment, answer_question
from app.services.ai.llm.base import LLMProvider

TOP_K = 5
MAX_GRAPH_LINES = 40
NO_EVIDENCE = "No encontré evidencia en los documentos para responder esa pregunta."


@dataclass
class Reference:
    document_id: str
    document_title: str
    page: int
    chunk_id: str
    quote: str


@dataclass
class AskResult:
    answer: str
    has_evidence: bool
    references: list[Reference] = field(default_factory=list)
    nodes: list[str] = field(default_factory=list)


def _graph_context(session: Session, chunk_ids: list[str]) -> tuple[list[str], list[str]]:
    """Nodes with evidence in the chunks, plus their neighbors at one hop (rejected relations left out)."""
    linked = list(
        dict.fromkeys(
            session.scalars(
                select(Evidence.node_id).where(Evidence.chunk_id.in_(chunk_ids), Evidence.node_id.is_not(None))
            )
        )
    )
    if not linked:
        return [], []
    relations = list(
        session.scalars(
            select(Relation)
            .where(Relation.status != "REJECTED")
            .where(or_(Relation.source_id.in_(linked), Relation.target_id.in_(linked)))
            .order_by(Relation.confidence.desc(), Relation.id)
        )
    )
    node_ids = list(dict.fromkeys([*linked, *(i for r in relations for i in (r.source_id, r.target_id))]))
    nodes = {n.id: n for n in session.scalars(select(Node).where(Node.id.in_(node_ids)))}
    lines = []
    for nid in node_ids:
        n = nodes[nid]
        attrs = "; ".join(f"{k}: {v}" for k, v in n.attributes.items())
        lines.append(
            f"{n.type} «{n.name}»" + (f": {n.description}" if n.description else "") + (f" ({attrs})" if attrs else "")
        )
    for r in relations:
        lines.append(f"«{nodes[r.source_id].name}» —{r.type}→ «{nodes[r.target_id].name}»")
    return node_ids, lines[:MAX_GRAPH_LINES]


def ask(
    session: Session,
    store,
    embedder,
    provider: LLMProvider,
    question: str,
    document_id: str | None = None,
    top_k: int = TOP_K,
) -> AskResult:
    vector = embedder.embed([question], prefix=QUERY_PREFIX)[0]
    ids = store.query_chunks(vector, top_k, document_id)
    found = {c.id: c for c in session.scalars(select(Chunk).where(Chunk.id.in_(ids)))}
    chunks = [found[i] for i in ids if i in found]  # Chroma order: closest first
    if not chunks:
        return AskResult(answer=NO_EVIDENCE, has_evidence=False)
    titles = {
        d.id: d.title for d in session.scalars(select(Document).where(Document.id.in_({c.document_id for c in chunks})))
    }
    fragments = [ContextFragment(titles[c.document_id], c.page_start, c.page_end, c.text) for c in chunks]
    node_ids, graph_lines = _graph_context(session, [c.id for c in chunks])

    response = answer_question(provider, question, fragments, graph_lines)

    references: list[Reference] = []
    seen: set[tuple[str, str]] = set()
    for citation in response.citations:
        if not 1 <= citation.fragment <= len(chunks):
            continue
        chunk = chunks[citation.fragment - 1]
        if (chunk.id, citation.quote) in seen or not verify_quote(citation.quote, chunk.text):
            continue
        seen.add((chunk.id, citation.quote))
        sentences = [
            (s.text, s.page)
            for s in session.scalars(
                select(Sentence).where(
                    Sentence.document_id == chunk.document_id,
                    Sentence.ordinal.between(chunk.sentence_start, chunk.sentence_end),
                )
            )
        ]
        references.append(
            Reference(
                document_id=chunk.document_id,
                document_title=titles[chunk.document_id],
                page=quote_page(citation.quote, sentences, chunk.page_start),
                chunk_id=chunk.id,
                quote=citation.quote,
            )
        )
    if not response.has_evidence or not references:
        return AskResult(answer=NO_EVIDENCE, has_evidence=False)
    return AskResult(answer=response.answer.strip(), has_evidence=True, references=references, nodes=node_ids)
