"""Graph, nodes and relations (DECISIONS §10; docs/API_CONTRACT.md)."""

from __future__ import annotations

from collections import defaultdict
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.database import get_session_factory
from app.models import Document, Evidence, Node, Relation
from app.services.ai.knowledge.impact import MAX_DEPTH, walk

router = APIRouter()


class EvidenceOut(BaseModel):
    document_id: str
    document_title: str
    chunk_id: str
    page: int
    quote: str


class NodeRelationOut(BaseModel):
    id: str
    type: str
    direction: Literal["out", "in"]
    other_node_id: str
    other_node_name: str
    status: str


class NodeOut(BaseModel):
    id: str
    type: str
    name: str
    description: str
    attributes: dict
    aliases: list[str]
    evidences: list[EvidenceOut]
    relations: list[NodeRelationOut]


class NodeRef(BaseModel):
    id: str
    name: str
    type: str


class RelationOut(BaseModel):
    id: str
    type: str
    source: NodeRef
    target: NodeRef
    explanation: str
    confidence: float
    origin: str
    status: str
    evidences: list[EvidenceOut]


class StatusIn(BaseModel):
    status: Literal["PROPOSED", "ACCEPTED", "REJECTED"]


def _evidences(session: Session, evidences: list[Evidence]) -> list[EvidenceOut]:
    titles = {
        d.id: d.title
        for d in session.scalars(select(Document).where(Document.id.in_({e.document_id for e in evidences})))
    }
    return [
        EvidenceOut(document_id=e.document_id, document_title=titles.get(e.document_id, ""), chunk_id=e.chunk_id,
                    page=e.page, quote=e.quote)
        for e in sorted(evidences, key=lambda e: (e.document_id, e.page, e.id))
    ]  # fmt: skip


def relation_out(session: Session, r: Relation) -> RelationOut:
    return RelationOut(
        id=r.id, type=r.type, source=NodeRef(id=r.source.id, name=r.source.name, type=r.source.type),
        target=NodeRef(id=r.target.id, name=r.target.name, type=r.target.type), explanation=r.explanation,
        confidence=r.confidence, origin=r.origin, status=r.status, evidences=_evidences(session, r.evidences),
    )  # fmt: skip


@router.get("/graph")
def get_graph(document_id: str | None = None, factory: sessionmaker[Session] = Depends(get_session_factory)) -> dict:
    """Cytoscape elements. With `document_id`, the nodes and relations that have evidence in that document."""
    with factory() as session:
        if document_id is not None and session.get(Document, document_id) is None:
            raise HTTPException(404, "El documento no existe")
        node_docs: dict[str, set[str]] = defaultdict(set)
        for node_id, doc_id in session.execute(
            select(Evidence.node_id, Evidence.document_id).where(Evidence.node_id.is_not(None))
        ):
            node_docs[node_id].add(doc_id)
        query = select(Node).order_by(Node.type, Node.name)
        relations_query = select(Relation).order_by(Relation.id)
        if document_id is not None:
            query = query.where(Node.id.in_(select(Evidence.node_id).where(Evidence.document_id == document_id)))
            relations_query = relations_query.where(
                Relation.id.in_(select(Evidence.relation_id).where(Evidence.document_id == document_id))
            )
        nodes = list(session.scalars(query))
        ids = {n.id for n in nodes}
        edges = [r for r in session.scalars(relations_query) if r.source_id in ids and r.target_id in ids]
        return {
            "elements": {
                "nodes": [
                    {"data": {"id": n.id, "type": n.type, "label": n.name, "document_ids": sorted(node_docs[n.id])}}
                    for n in nodes
                ],
                "edges": [
                    {
                        "data": {
                            "id": r.id,
                            "source": r.source_id,
                            "target": r.target_id,
                            "type": r.type,
                            "status": r.status,
                            "confidence": r.confidence,
                        }
                    }
                    for r in edges
                ],  # fmt: skip
            }
        }


@router.get("/nodes/{node_id}", response_model=NodeOut)
def get_node(node_id: str, factory: sessionmaker[Session] = Depends(get_session_factory)) -> NodeOut:
    with factory() as session:
        node = session.get(Node, node_id)
        if node is None:
            raise HTTPException(404, "El nodo no existe")
        relations = session.scalars(
            select(Relation)
            .where(or_(Relation.source_id == node_id, Relation.target_id == node_id))
            .order_by(Relation.type)
        )
        out = []
        for r in relations:
            other = r.target if r.source_id == node_id else r.source
            out.append(
                NodeRelationOut(id=r.id, type=r.type, direction="out" if r.source_id == node_id else "in",
                                other_node_id=other.id, other_node_name=other.name, status=r.status)
            )  # fmt: skip
        return NodeOut(
            id=node.id, type=node.type, name=node.name, description=node.description, attributes=node.attributes,
            aliases=node.aliases, evidences=_evidences(session, node.evidences), relations=out,
        )  # fmt: skip


@router.get("/relations/{relation_id}", response_model=RelationOut)
def get_relation(relation_id: str, factory: sessionmaker[Session] = Depends(get_session_factory)) -> RelationOut:
    with factory() as session:
        relation = session.get(Relation, relation_id)
        if relation is None:
            raise HTTPException(404, "La relación no existe")
        return relation_out(session, relation)


@router.patch("/relations/{relation_id}", response_model=RelationOut)
def set_relation_status(
    relation_id: str, body: StatusIn, factory: sessionmaker[Session] = Depends(get_session_factory)
) -> RelationOut:
    """A person accepts or rejects a PROPOSED relation, or puts it back to PROPOSED (DECISIONS §6-§7)."""
    with factory() as session:
        relation = session.get(Relation, relation_id)
        if relation is None:
            raise HTTPException(404, "La relación no existe")
        relation.status = body.status
        session.commit()
        return relation_out(session, relation)


class ReachedOut(BaseModel):
    id: str
    name: str
    type: str
    distance: int
    path: list[str]
    relation_type: str


class ImpactOut(BaseModel):
    node_id: str
    depth: int
    dependents: list[ReachedOut]
    affected: list[ReachedOut]


@router.get("/nodes/{node_id}/impact", response_model=ImpactOut)
def get_impact(
    node_id: str,
    depth: int = Query(default=2, ge=1, le=MAX_DEPTH),
    direction: Literal["dependents", "affected", "both"] = "both",
    factory: sessionmaker[Session] = Depends(get_session_factory),
) -> ImpactOut:
    """BFS from a node (DECISIONS §8): `dependents` over incoming relations, `affected` over outgoing ones."""
    with factory() as session:
        if session.get(Node, node_id) is None:
            raise HTTPException(404, "El nodo no existe")

        def run(way: str) -> list[ReachedOut]:
            return [ReachedOut(**vars(r)) for r in walk(session, node_id, depth, way)]

        return ImpactOut(
            node_id=node_id,
            depth=depth,
            dependents=run("in") if direction in ("dependents", "both") else [],
            affected=run("out") if direction in ("affected", "both") else [],
        )
