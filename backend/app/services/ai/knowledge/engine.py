"""Knowledge engine (DECISIONS §7): from validated extractions to nodes, relations and evidences in SQLite.

For each chunk: quotes are verified against the whole chunk text, relation types against the table of §6, and
each element is fused with an existing node of the same type when the normalized name is equal, or the cosine
of "name. description" is >= 0.92 and the names share enough words (`lexically_compatible`, DECISIONS §7: the
cosine of e5 on short names alone merges different roles). Aliases, attributes and every evidence are kept.
Everything enters as PROPOSED. Similarity alone never creates a relation: relations only come from the LLM, with a quote.

Chroma is not touched here: the caller loads the node vectors into a `NodeIndex` and stores the new ones."""

from __future__ import annotations

import re
import uuid
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol

import numpy as np
from sqlalchemy import delete, exists, select
from sqlalchemy.orm import Session

from app.models import Chunk, Evidence, Node, Relation
from app.schemas.extraction import ExtractedElement, FragmentExtraction
from app.services.ingestion.dedup import normalize_text

from .evidence import QUOTE_THRESHOLD, quote_page, quote_similarity, verify_quote
from .ontology import relation_allowed

FUSION_THRESHOLD = 0.92
LEXICAL_MIN = 0.6  # share of the shorter name's content words found in the other name (DECISIONS §7)
FUSION_CANDIDATES = 5  # nodes above the threshold that are checked for lexical compatibility, best cosine first
STOPWORDS = frozenset("de del la el los las y o u e en a al por para con un una que se su sus".split())
_WORD = re.compile(r"\w+")


def _content_words(name: str) -> list[str]:
    return [w for w in _WORD.findall(normalize_text(name)) if w not in STOPWORDS]


def lexically_compatible(a: str, b: str, minimum: float = LEXICAL_MIN) -> bool:
    """True when at least `minimum` of the shorter name's content words appear in the other name.

    Words match by their first 5 letters, which absorbs gender and number ("ordinario"/"ordinaria"). Names with no
    content word never match here; equal normalized names are fused earlier, without this check."""
    words_a, words_b = _content_words(a), _content_words(b)
    short, long_ = (words_a, words_b) if len(words_a) <= len(words_b) else (words_b, words_a)
    if not short:
        return False
    found = sum(1 for w in short if any(w[:5] == other[:5] for other in long_))
    return found / len(short) >= minimum


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> np.ndarray: ...


@dataclass
class ChunkContext:
    """What the engine needs from a chunk: its whole text and its sentences with their pages."""

    id: str
    document_id: str
    text: str
    page_start: int
    sentences: list[tuple[str, int]] = field(default_factory=list)  # (text, page)


class NodeIndex:
    """In-memory cosine index of node vectors (normalized e5), searched within one node type.

    The vectors live in a buffer that doubles when it fills up (adding a node used to copy the whole matrix with
    `np.vstack`: quadratic over a big document), and the rows of each type are kept apart, so a search no longer
    builds a mask over every node in Python."""

    def __init__(self, dim: int = 384) -> None:
        self.ids: list[str] = []
        self.types: list[str] = []
        self._buffer = np.zeros((16, dim), dtype=np.float32)
        self._rows: dict[str, list[int]] = {}

    @property
    def vectors(self) -> np.ndarray:
        return self._buffer[: len(self.ids)]

    @vectors.setter
    def vectors(self, value: np.ndarray) -> None:
        """Replace every vector at once (loading from Chroma); `ids` and `types` are set first."""
        self._buffer = np.array(value, dtype=np.float32, copy=True)
        self._reindex()

    def _reindex(self) -> None:
        self._rows = {}
        for row, node_type in enumerate(self.types):
            self._rows.setdefault(node_type, []).append(row)

    def add(self, node_id: str, node_type: str, vector: np.ndarray) -> None:
        row = len(self.ids)
        if row >= len(self._buffer):
            grown = np.zeros((max(16, 2 * len(self._buffer)), self._buffer.shape[1]), dtype=np.float32)
            grown[:row] = self._buffer[:row]
            self._buffer = grown
        self._buffer[row] = np.asarray(vector, dtype=np.float32)
        self.ids.append(node_id)
        self.types.append(node_type)
        self._rows.setdefault(node_type, []).append(row)

    def remove(self, node_ids: set[str]) -> None:
        keep = [i for i, nid in enumerate(self.ids) if nid not in node_ids]
        self._buffer = np.array(self._buffer[keep], dtype=np.float32, copy=True)
        self.ids = [self.ids[i] for i in keep]
        self.types = [self.types[i] for i in keep]
        self._reindex()

    def candidates(self, node_type: str, vector: np.ndarray, threshold: float, limit: int) -> list[str]:
        """Ids of the nodes of `node_type` with cosine >= `threshold`, best first, at most `limit`."""
        rows = self._rows.get(node_type)
        if not rows:
            return []
        scores = self._buffer[rows] @ np.asarray(vector, dtype=np.float32)
        order = np.argsort(-scores)[:limit]
        return [self.ids[rows[i]] for i in order if scores[i] >= threshold]


@dataclass
class GraphResult:
    stats: Counter = field(default_factory=Counter)
    new_nodes: list[tuple[str, str, str, np.ndarray]] = field(default_factory=list)  # id, type, text, vector
    node_ids: set[str] = field(default_factory=set)  # every node with evidence from these chunks
    node_chunks: dict[str, set[str]] = field(default_factory=dict)  # node id -> chunk ids where it appears
    node_vectors: dict[str, np.ndarray] = field(default_factory=dict)  # vector of each touched node


def node_text(name: str, description: str) -> str:
    return f"{name}. {description}".strip() if description else name


def _merge(node: Node, element: ExtractedElement) -> None:
    if normalize_text(element.name) != node.normalized_name:
        known = {normalize_text(a) for a in node.aliases}
        if normalize_text(element.name) not in known:
            node.aliases = [*node.aliases, element.name]  # reassign: JSON columns track assignment, not mutation
    new_attrs = {a.key: a.value for a in element.attributes if a.key and a.key not in node.attributes}
    if new_attrs:
        node.attributes = {**node.attributes, **new_attrs}
    if not node.description and element.description:
        node.description = element.description


def _find_node(
    session: Session,
    index: NodeIndex,
    element: ExtractedElement,
    vector,
    threshold: float,
    names: dict[tuple[str, str], str],
):
    """The node this element is: the one with the same type and name (`names`, loaded once per graph), or one whose
    vector is close and whose name is lexically compatible."""
    same_name = names.get((element.type.value, normalize_text(element.name)))
    if same_name is not None and (node := session.get(Node, same_name)) is not None:
        return node
    for node_id in index.candidates(element.type.value, vector, threshold, FUSION_CANDIDATES):
        node = session.get(Node, node_id)
        if node is not None and any(lexically_compatible(element.name, known) for known in (node.name, *node.aliases)):
            return node
    return None


def build_graph(
    session: Session,
    chunks: Sequence[ChunkContext],
    extractions: dict[str, FragmentExtraction],
    embedder: Embedder,
    index: NodeIndex,
    *,
    fusion_threshold: float = FUSION_THRESHOLD,
    quote_threshold: float = QUOTE_THRESHOLD,
) -> GraphResult:
    result = GraphResult()
    stats = result.stats
    by_id = {c.id: c for c in chunks}

    # 1. elements whose quote exists in their chunk
    kept: list[tuple[ChunkContext, ExtractedElement]] = []
    for chunk_id, fragment in extractions.items():
        chunk = by_id[chunk_id]
        for element in fragment.elements:
            stats["elements"] += 1
            if not element.name.strip() or not verify_quote(element.quote, chunk.text, quote_threshold):
                stats["elements_dropped_bad_quote"] += 1
                continue
            kept.append((chunk, element))
    vectors = embedder.embed([node_text(e.name, e.description) for _, e in kept]) if kept else []

    # 2. fuse or create nodes; every kept element leaves an evidence
    names: dict[tuple[str, str], str] = {}  # one query for all the elements, not one per element
    for node_id, node_type, normalized in session.execute(select(Node.id, Node.type, Node.normalized_name)):
        names.setdefault((node_type, normalized), node_id)
    local: dict[tuple[str, str], str] = {}  # (chunk id, element id) -> node id
    for (chunk, element), vector in zip(kept, vectors):
        node = _find_node(session, index, element, vector, fusion_threshold, names)
        if node is not None:
            _merge(node, element)
            stats["nodes_merged"] += 1
        else:
            node = Node(
                id=str(uuid.uuid4()),
                type=element.type.value,
                name=element.name.strip(),
                normalized_name=normalize_text(element.name),
                description=element.description.strip(),
                attributes={a.key: a.value for a in element.attributes if a.key},
                aliases=[],
            )
            session.add(node)
            session.flush()
            index.add(node.id, node.type, vector)
            names.setdefault((node.type, node.normalized_name), node.id)
            result.new_nodes.append((node.id, node.type, node_text(node.name, node.description), vector))
            stats["nodes_created"] += 1
        _add_evidence(session, chunk, element.quote, node_id=node.id)
        local[(chunk.id, element.id)] = node.id
        result.node_ids.add(node.id)
        result.node_chunks.setdefault(node.id, set()).add(chunk.id)
        result.node_vectors.setdefault(node.id, np.asarray(vector, dtype=np.float32))

    # 3. relations inside each chunk
    for chunk_id, fragment in extractions.items():
        chunk = by_id[chunk_id]
        for rel in fragment.relations:
            stats["relations"] += 1
            source_id, target_id = local.get((chunk_id, rel.source)), local.get((chunk_id, rel.target))
            if source_id is None or target_id is None:
                stats["relations_dropped_unknown_element"] += 1
                continue
            if not verify_quote(rel.quote, chunk.text, quote_threshold):
                stats["relations_dropped_bad_quote"] += 1
                continue
            if source_id == target_id:
                stats["relations_dropped_self"] += 1
                continue
            source, target = session.get(Node, source_id), session.get(Node, target_id)
            if not relation_allowed(rel.type.value, source.type, target.type):
                stats["relations_dropped_bad_type"] += 1
                continue
            add_relation(
                session,
                stats,
                source_id=source_id,
                target_id=target_id,
                relation_type=rel.type.value,
                explanation=rel.explanation,
                origin="chunk",
                evidences=[(chunk, rel.quote)],
            )
    session.flush()
    return result


def add_relation(
    session: Session,
    stats: Counter,
    *,
    source_id: str,
    target_id: str,
    relation_type: str,
    explanation: str,
    origin: str,
    evidences: Sequence[tuple[ChunkContext, str]],
) -> Relation:
    """Create the relation (PROPOSED) or, if the same (source, type, target) exists, add the evidence to it.

    The confidence is never taken from the model: it is computed from the evidence (DECISIONS §6)."""
    relation = session.scalars(
        select(Relation).where(
            Relation.source_id == source_id, Relation.target_id == target_id, Relation.type == relation_type
        )
    ).first()
    if relation is None:
        relation = Relation(
            id=str(uuid.uuid4()),
            type=relation_type,
            source_id=source_id,
            target_id=target_id,
            explanation=explanation.strip(),
            confidence=0.0,
            origin=origin,
            status="PROPOSED",
        )
        session.add(relation)
        session.flush()
        stats[f"relations_created_{origin}"] += 1
    else:
        stats["relations_merged"] += 1
    for chunk, quote in evidences:
        _add_evidence(session, chunk, quote, relation_id=relation.id)
    session.flush()
    relation.confidence = relation_confidence(session, relation.id)
    return relation


def relation_confidence(session: Session, relation_id: str) -> float:
    """`Q * (0.7 + 0.3 * (1 - 1/n))` over the n evidences of the relation (DECISIONS §6).

    Q is the mean similarity of each evidence quote against the text of its chunk (rapidfuzz), so a quote that
    barely matches weighs less, and every extra distinct evidence raises the ceiling from 0.70 towards 1.0."""
    similarities = [
        quote_similarity(quote, text)
        for quote, text in session.execute(
            select(Evidence.quote, Chunk.text)
            .join(Chunk, Chunk.id == Evidence.chunk_id)
            .where(Evidence.relation_id == relation_id)
        )
    ]
    if not similarities:
        return 0.0
    n = len(similarities)
    return round(min(sum(similarities) / n * (0.7 + 0.3 * (1 - 1 / n)), 1.0), 3)


def _add_evidence(
    session: Session, chunk: ChunkContext, quote: str, *, node_id: str | None = None, relation_id: str | None = None
) -> None:
    """One evidence per (owner, document, quote). The model may extract the same element or relation twice, and
    neighbouring chunks share a sentence (the chunk overlap), so the same quote would show up twice in the app."""
    owner = Evidence.node_id == node_id if node_id is not None else Evidence.relation_id == relation_id
    if session.scalars(
        select(Evidence.id).where(owner, Evidence.document_id == chunk.document_id, Evidence.quote == quote)
    ).first():
        return
    session.add(
        Evidence(
            id=str(uuid.uuid4()),
            node_id=node_id,
            relation_id=relation_id,
            document_id=chunk.document_id,
            chunk_id=chunk.id,
            page=quote_page(quote, chunk.sentences, chunk.page_start),
            quote=quote,
        )
    )


def remove_orphans(session: Session) -> set[str]:
    """Delete nodes and relations left without evidence (e.g. after re-processing a document).

    Returns the ids of the removed nodes, so the caller can drop them from Chroma and from the `NodeIndex`."""
    has_node_evidence = exists().where(Evidence.node_id == Node.id)
    orphan_nodes = set(session.scalars(select(Node.id).where(~has_node_evidence)))
    if orphan_nodes:
        session.execute(
            delete(Relation).where(Relation.source_id.in_(orphan_nodes) | Relation.target_id.in_(orphan_nodes))
        )
        session.execute(delete(Node).where(Node.id.in_(orphan_nodes)))
    session.execute(delete(Relation).where(~exists().where(Evidence.relation_id == Relation.id)))
    session.flush()
    session.expire_all()
    return orphan_nodes
