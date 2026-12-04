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
from app.services.ai.llm.relating import NodeSide, PairInput, relate_pairs
from app.services.ingestion.dedup import normalize_text

from .engine import ChunkContext, GraphResult, add_relation
from .evidence import verify_quote
from .ontology import ALLOWED, relation_allowed

PAIR_THRESHOLD = 0.80
TOP_K = 3
MAX_PAIRS = 60


def _any_allowed(type_a: str, type_b: str) -> bool:
    return any((type_a, type_b) in pairs or (type_b, type_a) in pairs for pairs in ALLOWED.values())


def _related(session: Session, a: str, b: str) -> bool:
    return (
        session.scalars(
            select(Relation.id).where(
                or_(
                    (Relation.source_id == a) & (Relation.target_id == b),
                    (Relation.source_id == b) & (Relation.target_id == a),
                )
            )
        ).first()
        is not None
    )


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
    pairs = [(a, b, s) for (a, b), s in ranked if not _related(session, a, b)]
    return pairs[:max_pairs]


def _context(chunk: ChunkContext, quote: str) -> str:
    """The sentence of the chunk that holds the quote, or the whole chunk if the quote spans several."""
    q = normalize_text(quote)
    best = max(chunk.sentences, key=lambda s: fuzz.partial_ratio(q, normalize_text(s[0])), default=None)
    if best is not None and fuzz.partial_ratio(q, normalize_text(best[0])) >= 90:
        return best[0]
    return chunk.text


def _side(session: Session, node_id: str, document_id: str, by_chunk: dict[str, ChunkContext]):
    node = session.get(Node, node_id)
    evidence = session.scalars(
        select(Evidence).where(
            Evidence.node_id == node_id, Evidence.document_id == document_id, Evidence.chunk_id.in_(by_chunk)
        )
    ).first()
    chunk = by_chunk[evidence.chunk_id]
    side = NodeSide(node.id, node.type, node.name, node.description, _context(chunk, evidence.quote))
    return side, chunk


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
            confidence=decision.confidence,
            origin="cross_chunk",
            evidences=[(chunk_a, decision.quote_a), (chunk_b, decision.quote_b)],
        )
    session.flush()
    return stats
