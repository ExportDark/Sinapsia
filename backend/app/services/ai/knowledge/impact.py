"""Structural queries (DECISIONS §8): breadth-first walk from a node.

`dependents` follows incoming relations (who requires it, its parts, who involves it); `affected` follows outgoing
ones (what it constrains, triggers, modifies or precedes). REJECTED relations are not walked."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Node, Relation

MAX_DEPTH = 5


@dataclass
class Reached:
    id: str
    name: str
    type: str
    distance: int
    path: list[str]
    relation_type: str  # type of the last relation of the path


def load_edges(session: Session) -> list[tuple[str, str, str]]:
    """(source, target, type) of every relation that is not rejected: loaded once for both directions of a query."""
    rows = session.execute(
        select(Relation.source_id, Relation.target_id, Relation.type).where(Relation.status != "REJECTED")
    )
    return [(source, target, kind) for source, target, kind in rows]


def walk(
    session: Session, start: str, depth: int, direction: str, edges_list: list[tuple[str, str, str]] | None = None
) -> list[Reached]:
    """`direction`: "in" (dependents) or "out" (affected). `edges_list` is `load_edges` when already loaded."""
    edges: dict[str, list[tuple[str, str]]] = {}
    for source, target, kind in edges_list if edges_list is not None else load_edges(session):
        here, there = (target, source) if direction == "in" else (source, target)
        edges.setdefault(here, []).append((there, kind))
    seen = {start}
    found: list[tuple[str, int, list[str], str]] = []
    queue = deque([(start, [start])])
    while queue:
        node_id, path = queue.popleft()
        if len(path) - 1 >= depth:
            continue
        for neighbor, relation_type in sorted(edges.get(node_id, [])):
            if neighbor not in seen:
                seen.add(neighbor)
                found.append((neighbor, len(path), [*path, neighbor], relation_type))
                queue.append((neighbor, [*path, neighbor]))
    nodes = {n.id: n for n in session.scalars(select(Node).where(Node.id.in_([f[0] for f in found])))}
    return [
        Reached(id=nid, name=nodes[nid].name, type=nodes[nid].type, distance=d, path=p, relation_type=t)
        for nid, d, p, t in found
    ]
