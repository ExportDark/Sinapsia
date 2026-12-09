"""Second pass between chunks (DECISIONS §7): similar nodes from different chunks are proposed as pairs and the
LLM decides. Pairs: cosine >= 0.80, top-k per node, a total cap, only when some relation type is allowed between
their types and they are not related yet. A created relation is `cross_chunk` and keeps one evidence per side."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

import numpy as np
from rapidfuzz import fuzz
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Evidence, Node, Relation
from app.services.ai.llm.base import LLMProvider
from app.services.ai.llm.relating import CONDITION_GUIDE, STRUCTURE_GUIDE, NodeSide, PairInput, relate_pairs
from app.services.ingestion.dedup import normalize_text

from .engine import ChunkContext, GraphResult, add_relation
from .evidence import verify_quote
from .ontology import ALLOWED, relation_allowed

PAIR_THRESHOLD = 0.80
TOP_K = 3
MAX_PAIRS = 60
CONDITION_PARTNERS = 8  # candidates per isolated CONDITION node
CONDITION_MAX_PAIRS = 100
STRUCTURE_MAX_PAIRS = 150


def _any_allowed(type_a: str, type_b: str) -> bool:
    return any((type_a, type_b) in pairs or (type_b, type_a) in pairs for pairs in ALLOWED.values())


def _related_set(session: Session, node_ids: Sequence[str]) -> set[frozenset[str]]:
    """Every pair of the given nodes that already has a relation, in either direction: a few queries instead of
    one per candidate pair (the candidates are many, the relations few)."""
    ids = list(node_ids)
    found: set[frozenset[str]] = set()
    for start in range(0, len(ids), 500):  # SQLite limits the parameters of one statement
        batch = ids[start : start + 500]
        for source, target in session.execute(
            select(Relation.source_id, Relation.target_id).where(
                or_(Relation.source_id.in_(batch), Relation.target_id.in_(batch))
            )
        ):
            found.add(frozenset((source, target)))
    return found


def select_pairs(
    session: Session,
    result: GraphResult,
    *,
    threshold: float = PAIR_THRESHOLD,
    top_k: int = TOP_K,
    max_pairs: int = MAX_PAIRS,
) -> list[tuple[str, str, float]]:
    if len(result.node_ids) < 2:
        return []
    nodes = {n.id: n for n in session.scalars(select(Node).where(Node.id.in_(result.node_ids)))}
    # order by what the extraction decides (type and name), not by the random uuids: the same document gives the
    # same pairs and the same prompts, so a second run is served by the cache
    ids = sorted(result.node_ids, key=lambda i: (nodes[i].type, nodes[i].normalized_name, nodes[i].name, i))
    position = {node_id: k for k, node_id in enumerate(ids)}
    types = {i: nodes[i].type for i in ids}
    matrix = np.stack([result.node_vectors[i] for i in ids])
    sims = matrix @ matrix.T
    chosen: dict[tuple[str, str], float] = {}
    for i, a in enumerate(ids):
        candidates = []
        for j in np.argsort(-sims[i], kind="stable"):
            b = ids[int(j)]
            score = float(sims[i, j])
            if score < threshold:
                break
            if b == a or result.node_chunks[a] & result.node_chunks[b] or not _any_allowed(types[a], types[b]):
                continue
            candidates.append((b, score))
            if len(candidates) == top_k:
                break
        for b, score in candidates:
            key = (a, b) if position[a] < position[b] else (b, a)
            chosen[key] = max(chosen.get(key, 0.0), score)
    ranked = sorted(chosen.items(), key=lambda kv: (-kv[1], position[kv[0][0]], position[kv[0][1]]))
    related = _related_set(session, ids)
    pairs = [(a, b, s) for (a, b), s in ranked if frozenset((a, b)) not in related]
    return pairs[:max_pairs]


def _context(chunk: ChunkContext, quote: str) -> str:
    """The sentence of the chunk that holds the quote, or the whole chunk if the quote spans several."""
    q = normalize_text(quote)
    best = max(chunk.sentences, key=lambda s: fuzz.partial_ratio(q, normalize_text(s[0])), default=None)
    if best is not None and fuzz.partial_ratio(q, normalize_text(best[0])) >= 90:
        return best[0]
    return chunk.text


def _side(session: Session, node_id: str, document_id: str, by_chunk: dict[str, ChunkContext], chunk_id=None):
    """The node with the context of one of its quotes. With `chunk_id` the context must come from that chunk: the
    quote is the one stored for the node (neighbouring chunks share sentences, so it may be stored under the other
    chunk) and has to be in the chunk text; None if the node has no such quote."""
    node = session.get(Node, node_id)
    query = select(Evidence).where(
        Evidence.node_id == node_id, Evidence.document_id == document_id, Evidence.chunk_id.in_(by_chunk)
    )
    if chunk_id is None:
        evidence = session.scalars(query).first()
        chunk = by_chunk[evidence.chunk_id]
    else:
        chunk = by_chunk[chunk_id]
        evidence = next(
            (e for e in session.scalars(query.order_by(Evidence.quote)) if verify_quote(e.quote, chunk.text)), None
        )
        if evidence is None:
            return None, chunk
    return NodeSide(node.id, node.type, node.name, node.description, _context(chunk, evidence.quote)), chunk


def run_second_pass(
    session: Session,
    provider: LLMProvider,
    result: GraphResult,
    chunks: Sequence[ChunkContext],
    document_id: str,
    **pair_limits,
) -> Counter:
    stats: Counter = Counter()
    by_chunk = {c.id: c for c in chunks}
    pairs = select_pairs(session, result, **pair_limits)
    stats["pairs_proposed"] = len(pairs)
    if not pairs:
        return stats
    inputs, chunk_of = [], {}
    for a, b, _ in pairs:
        side_a, chunk_a = _side(session, a, document_id, by_chunk)
        side_b, chunk_b = _side(session, b, document_id, by_chunk)
        inputs.append(PairInput(side_a, side_b))
        chunk_of[(a, b)] = (chunk_a, chunk_b)
    decisions, requests = relate_pairs(provider, inputs)
    stats["requests"] = requests
    for pair, decision in decisions:
        stats["pairs_related"] += 1
        chunk_a, chunk_b = chunk_of[(pair.a.node_id, pair.b.node_id)]
        if not (verify_quote(decision.quote_a, chunk_a.text) and verify_quote(decision.quote_b, chunk_b.text)):
            stats["relations_dropped_bad_quote"] += 1
            continue
        source, target = (pair.a, pair.b) if decision.direction.value == "A_TO_B" else (pair.b, pair.a)
        if not relation_allowed(decision.type.value, source.type, target.type):
            stats["relations_dropped_bad_type"] += 1
            continue
        add_relation(
            session,
            stats,
            source_id=source.node_id,
            target_id=target.node_id,
            relation_type=decision.type.value,
            explanation=decision.explanation,
            origin="cross_chunk",
            evidences=[(chunk_a, decision.quote_a), (chunk_b, decision.quote_b)],
        )
    session.flush()
    return stats


def select_condition_pairs(
    session: Session,
    result: GraphResult,
    *,
    partners: int = CONDITION_PARTNERS,
    max_pairs: int = CONDITION_MAX_PAIRS,
) -> list[tuple[str, str, str]]:
    """(condition, partner, shared chunk) for each CONDITION node that has no relation at all: the partners are the
    PROCESS, RULE or EXCEPTION nodes of the same chunk, closest first. Order depends on names, not on random ids."""
    nodes = {n.id: n for n in session.scalars(select(Node).where(Node.id.in_(result.node_ids)))}
    key = lambda i: (nodes[i].type, nodes[i].normalized_name, nodes[i].name, i)  # noqa: E731
    pairs: list[tuple[str, str, str]] = []
    for cid in sorted((i for i in nodes if nodes[i].type == "CONDITION"), key=key):
        if session.scalars(
            select(Relation.id).where(or_(Relation.source_id == cid, Relation.target_id == cid))
        ).first():
            continue
        shared = [
            i
            for i in nodes
            if nodes[i].type in ("PROCESS", "RULE", "EXCEPTION") and result.node_chunks[i] & result.node_chunks[cid]
        ]
        shared.sort(key=lambda i: (-float(result.node_vectors[cid] @ result.node_vectors[i]), *key(i)))
        for other in shared[:partners]:
            chunk_id = sorted(result.node_chunks[cid] & result.node_chunks[other])[0]
            pairs.append((cid, other, chunk_id))
    return pairs[:max_pairs]


def _relate_same_chunk(
    session: Session,
    provider: LLMProvider,
    chunks: Sequence[ChunkContext],
    document_id: str,
    pairs: list[tuple[str, str, str]],
    guide: str,
) -> Counter:
    """The model decides on (node, node, chunk) pairs of one chunk, quoting both sides; the quotes and the allowed
    types are checked like in the second pass and the relation is created as `chunk`."""
    stats: Counter = Counter()
    by_chunk = {c.id: c for c in chunks}
    stats["pairs_proposed"] = len(pairs)
    inputs, chunk_of = [], {}
    for a, b, chunk_id in pairs:
        side_a, chunk = _side(session, a, document_id, by_chunk, chunk_id)
        side_b, _ = _side(session, b, document_id, by_chunk, chunk_id)
        if side_a is None or side_b is None:
            stats["pairs_without_quote"] += 1
            continue
        inputs.append(PairInput(side_a, side_b))
        chunk_of[(a, b)] = chunk
    if not inputs:
        return stats
    decisions, requests = relate_pairs(provider, inputs, guide=guide)
    stats["requests"] = requests
    for pair, decision in decisions:
        stats["pairs_related"] += 1
        chunk = chunk_of[(pair.a.node_id, pair.b.node_id)]
        if not (verify_quote(decision.quote_a, chunk.text) and verify_quote(decision.quote_b, chunk.text)):
            stats["relations_dropped_bad_quote"] += 1
            continue
        source, target = (pair.a, pair.b) if decision.direction.value == "A_TO_B" else (pair.b, pair.a)
        if not relation_allowed(decision.type.value, source.type, target.type):
            if not relation_allowed(decision.type.value, target.type, source.type):
                stats["relations_dropped_bad_type"] += 1
                continue
            # the ontology fixes the direction of the type between these two node types (e.g. REQUIRES goes from
            # the PROCESS to the CONDITION); the model related them and both quotes are verified, so only the
            # orientation is wrong
            source, target = target, source
            stats["relations_direction_fixed"] += 1
        add_relation(
            session,
            stats,
            source_id=source.node_id,
            target_id=target.node_id,
            relation_type=decision.type.value,
            explanation=decision.explanation,
            origin="chunk",
            evidences=[(chunk, decision.quote_a), (chunk, decision.quote_b)],
        )
    session.flush()
    return stats


def run_condition_pass(
    session: Session,
    provider: LLMProvider,
    result: GraphResult,
    chunks: Sequence[ChunkContext],
    document_id: str,
    **limits,
) -> Counter:
    """Third step: a CONDITION node the extraction left without relations is paired with the nodes of its own chunk
    and the model decides, quoting both sides; the quotes and the allowed types are checked like in the second pass."""
    pairs = select_condition_pairs(session, result, **limits)
    return _relate_same_chunk(session, provider, chunks, document_id, pairs, CONDITION_GUIDE) if pairs else Counter()


def select_structure_pairs(
    session: Session, result: GraphResult, *, max_pairs: int = STRUCTURE_MAX_PAIRS
) -> list[tuple[str, str, str]]:
    """(node, node, shared chunk) for the non-ENTITY nodes of one chunk that are not related yet and whose types allow
    some relation. Between a PROCESS or RULE and an ENTITY the ontology only allows INVOLVES (CONSTRAINS from a RULE),
    so the extraction piles up INVOLVES; these pairs are where PRECEDES, TRIGGERS, REQUIRES, CONSTRAINS or PART_OF
    can show up. Closest by cosine first; the order depends on names, not on random ids."""
    nodes = {n.id: n for n in session.scalars(select(Node).where(Node.id.in_(result.node_ids)))}
    key = lambda i: (nodes[i].type, nodes[i].normalized_name, nodes[i].name, i)  # noqa: E731
    ids = sorted((i for i in nodes if nodes[i].type != "ENTITY"), key=key)
    related = _related_set(session, ids)
    # pairs only inside a chunk (the old loop tried every pair of nodes of the document and intersected their chunks);
    # the chunk reported for a pair is the first, in order, of the ones the two nodes share
    in_chunk: dict[str, list[int]] = {}
    for x, a in enumerate(ids):
        for chunk_id in result.node_chunks[a]:
            in_chunk.setdefault(chunk_id, []).append(x)
    first_chunk: dict[tuple[int, int], str] = {}
    for chunk_id in sorted(in_chunk):
        members = sorted(in_chunk[chunk_id])
        for i, x in enumerate(members):
            for y in members[i + 1 :]:
                first_chunk.setdefault((x, y), chunk_id)
    found: list[tuple[float, int, int, str]] = []
    for (x, y), chunk_id in first_chunk.items():
        a, b = ids[x], ids[y]
        if _any_allowed(nodes[a].type, nodes[b].type) and frozenset((a, b)) not in related:
            found.append((-float(result.node_vectors[a] @ result.node_vectors[b]), x, y, chunk_id))
    found.sort()
    return [(ids[x], ids[y], chunk) for _, x, y, chunk in found[:max_pairs]]


def run_structure_pass(
    session: Session,
    provider: LLMProvider,
    result: GraphResult,
    chunks: Sequence[ChunkContext],
    document_id: str,
    **limits,
) -> Counter:
    """Fourth step: same-chunk pairs of non-ENTITY nodes (see `select_structure_pairs`); the model decides."""
    pairs = select_structure_pairs(session, result, **limits)
    return _relate_same_chunk(session, provider, chunks, document_id, pairs, STRUCTURE_GUIDE) if pairs else Counter()
