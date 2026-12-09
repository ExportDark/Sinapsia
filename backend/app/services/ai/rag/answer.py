"""RAG (DECISIONS §8): "query: <question>" -> top-k chunks in Chroma + their nodes and 1-hop neighbors -> the LLM
answers only from that context, marking each fact with a numbered citation ([1], [2]) whose source (document, page,
short quote) travels in `references`, in the same order.

Every citation is verified against its chunk (like the evidences of the graph). An answer without a single
verified citation is replaced by "no evidence": every answer the user sees carries a reference (§12)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Chunk, Document, Evidence, Node, Relation, Sentence
from app.services.ai.embeddings.e5 import QUERY_PREFIX
from app.services.ai.knowledge.evidence import quote_page, verify_quote
from app.services.ai.llm.answering import ContextFragment, answer_question
from app.services.ai.llm.base import LLMProvider

TOP_K = 5
MAX_NODE_LINES = 20  # nodes and relations are cut apart: with many nodes the relations used to be cut off entirely
MAX_RELATION_LINES = 25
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


MAX_QUOTE_CHARS = 240
_MARKER = re.compile(r"\[\s*(\d+(?:\s*[,;]\s*\d+)*)\s*\]")
_FILE_CITATION = re.compile(r"\[[^\[\]]*,\s*pp?\.\s*\d[^\[\]]*\]")  # "[Reglamento, p. 3]": the old format, never shown


def _shorten(quote: str) -> str:
    """A very long quote is cut at a word; it was verified whole, the shown part is a prefix of it."""
    quote = " ".join(quote.split())
    if len(quote) <= MAX_QUOTE_CHARS:
        return quote
    return quote[:MAX_QUOTE_CHARS].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def number_citations(answer: str, verified: dict[int, Reference]) -> tuple[str, list[Reference]]:
    """Renumber the markers of the answer so that `[k]` is `references[k-1]`.

    The model marks facts with the number of the fragment it used (1..top_k); the person sees only the fragments
    that had a verified quote, numbered in the order they first appear in the text (those never marked go last).
    Markers of fragments without a verified quote are removed, and so is any file name the model wrote anyway."""
    answer = _FILE_CITATION.sub("", answer)
    order: dict[int, int] = {}
    for match in _MARKER.finditer(answer):
        for n in map(int, re.split(r"\s*[,;]\s*", match.group(1))):
            if n in verified and n not in order:
                order[n] = len(order) + 1
    for n in verified:
        order.setdefault(n, len(order) + 1)

    def renumber(match: re.Match[str]) -> str:
        shown = sorted({order[n] for n in map(int, re.split(r"\s*[,;]\s*", match.group(1))) if n in order})
        return f"[{', '.join(map(str, shown))}]" if shown else ""

    answer = _MARKER.sub(renumber, answer)
    answer = re.sub(r"[ \t]{2,}", " ", re.sub(r"[ \t]+([.,;:])", r"\1", answer)).strip()
    return answer, [verified[n] for n in sorted(order, key=order.get)]


def _graph_context(
    session: Session, chunk_ids: list[str], document_id: str | None = None
) -> tuple[list[str], list[str]]:
    """Nodes with evidence in the chunks, plus their neighbors at one hop (rejected relations left out). With
    `document_id` the neighbors come only from relations that document supports."""
    linked = list(
        dict.fromkeys(
            session.scalars(
                select(Evidence.node_id).where(Evidence.chunk_id.in_(chunk_ids), Evidence.node_id.is_not(None))
            )
        )
    )
    if not linked:
        return [], []
    query = (
        select(Relation)
        .where(Relation.status != "REJECTED")
        .where(or_(Relation.source_id.in_(linked), Relation.target_id.in_(linked)))
        .order_by(Relation.confidence.desc(), Relation.id)
    )
    if document_id is not None:
        query = query.where(Relation.id.in_(select(Evidence.relation_id).where(Evidence.document_id == document_id)))
    relations = list(session.scalars(query))
    node_ids = list(dict.fromkeys([*linked, *(i for r in relations for i in (r.source_id, r.target_id))]))
    nodes = {n.id: n for n in session.scalars(select(Node).where(Node.id.in_(node_ids)))}
    node_ids = node_ids[:MAX_NODE_LINES]
    lines = []
    for nid in node_ids:
        n = nodes[nid]
        attrs = "; ".join(f"{k}: {v}" for k, v in n.attributes.items())
        lines.append(
            f"{n.type} «{n.name}»" + (f": {n.description}" if n.description else "") + (f" ({attrs})" if attrs else "")
        )
    for r in relations[:MAX_RELATION_LINES]:
        # a relation nobody has accepted yet is told as such: the model must not state it as a fact
        status = " (propuesta, sin revisar)" if r.status == "PROPOSED" else ""
        lines.append(f"«{nodes[r.source_id].name}» —{r.type}→ «{nodes[r.target_id].name}»{status}")
    return node_ids, lines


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
    node_ids, graph_lines = _graph_context(session, [c.id for c in chunks], document_id)
    # read-only so far: end the transaction so the SQLite connection goes back to the pool while the model answers
    # (a slow answer, or its retries, used to keep it busy for minutes)
    session.commit()

    response = answer_question(provider, question, fragments, graph_lines)

    verified: dict[int, Reference] = {}  # fragment number in the prompt -> its source (one per fragment)
    for citation in response.citations:
        if not 1 <= citation.fragment <= len(chunks) or citation.fragment in verified:
            continue
        chunk = chunks[citation.fragment - 1]
        if not verify_quote(citation.quote, chunk.text):
            continue
        sentences = [
            (s.text, s.page)
            for s in session.scalars(
                select(Sentence).where(
                    Sentence.document_id == chunk.document_id,
                    Sentence.ordinal.between(chunk.sentence_start, chunk.sentence_end),
                )
            )
        ]
        verified[citation.fragment] = Reference(
            document_id=chunk.document_id,
            document_title=titles[chunk.document_id],
            page=quote_page(citation.quote, sentences, chunk.page_start),
            chunk_id=chunk.id,
            quote=_shorten(citation.quote),
        )
    if not response.has_evidence or not verified:
        return AskResult(answer=NO_EVIDENCE, has_evidence=False)
    answer, references = number_citations(response.answer, verified)
    return AskResult(answer=answer, has_evidence=True, references=references, nodes=node_ids)
