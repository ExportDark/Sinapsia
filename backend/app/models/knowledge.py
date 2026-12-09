"""Knowledge graph tables: nodes, relations and their evidences (docs/DATA_MODEL.md, DECISIONS §6, §15.3, §15.6)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .document import Base, _now

NODE_TYPES = ("RULE", "CONDITION", "PROCESS", "ENTITY", "EXCEPTION")  # DOCUMENT is the documents table (§15.2)
RELATION_TYPES = ("REQUIRES", "CONSTRAINS", "TRIGGERS", "EXCEPTION_TO", "INVOLVES", "PART_OF", "PRECEDES")
RELATION_STATUSES = ("PROPOSED", "ACCEPTED", "REJECTED")
RELATION_ORIGINS = ("chunk", "cross_chunk")


class Node(Base):
    """A graph element. Nodes have no status in the MVP (§15.3); the link to documents goes through evidences."""

    __tablename__ = "nodes"
    __table_args__ = (Index("ix_nodes_type_normalized", "type", "normalized_name"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    type: Mapped[str] = mapped_column(String)
    name: Mapped[str] = mapped_column(Text)
    normalized_name: Mapped[str] = mapped_column(Text)  # lowercase, no accents, collapsed spaces
    description: Mapped[str] = mapped_column(Text, default="")
    attributes: Mapped[dict] = mapped_column(JSON, default=dict)  # free: amounts, deadlines, thresholds, units
    aliases: Mapped[list] = mapped_column(JSON, default=list)

    evidences: Mapped[list[Evidence]] = relationship(
        back_populates="node", cascade="all, delete-orphan", passive_deletes=True
    )


class Relation(Base):
    __tablename__ = "relations"
    __table_args__ = (
        Index("ix_relations_source", "source_id"),
        Index("ix_relations_target", "target_id"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    type: Mapped[str] = mapped_column(String)
    source_id: Mapped[str] = mapped_column(ForeignKey("nodes.id", ondelete="CASCADE"))
    target_id: Mapped[str] = mapped_column(ForeignKey("nodes.id", ondelete="CASCADE"))
    explanation: Mapped[str] = mapped_column(Text, default="")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    origin: Mapped[str] = mapped_column(String, default="chunk")  # "chunk" | "cross_chunk"
    status: Mapped[str] = mapped_column(String, default="PROPOSED")  # everything made by AI starts PROPOSED
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)

    source: Mapped[Node] = relationship(foreign_keys=[source_id])
    target: Mapped[Node] = relationship(foreign_keys=[target_id])
    evidences: Mapped[list[Evidence]] = relationship(
        back_populates="relation", cascade="all, delete-orphan", passive_deletes=True
    )


class Evidence(Base):
    """A verified quote. Exactly one of `node_id` / `relation_id`; a cross_chunk relation has one per side."""

    __tablename__ = "evidences"
    __table_args__ = (
        CheckConstraint("(node_id IS NULL) <> (relation_id IS NULL)", name="ck_evidence_one_owner"),
        Index("ix_evidences_node", "node_id"),
        Index("ix_evidences_relation", "relation_id"),
        # covering the per-document graph: which documents support each node / relation, without touching the table
        Index("ix_evidences_node_document", "node_id", "document_id"),
        Index("ix_evidences_relation_document", "relation_id", "document_id"),
        Index("ix_evidences_document", "document_id"),
        Index("ix_evidences_chunk", "chunk_id"),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    node_id: Mapped[str | None] = mapped_column(ForeignKey("nodes.id", ondelete="CASCADE"), nullable=True)
    relation_id: Mapped[str | None] = mapped_column(ForeignKey("relations.id", ondelete="CASCADE"), nullable=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    chunk_id: Mapped[str] = mapped_column(ForeignKey("chunks.id", ondelete="CASCADE"))
    page: Mapped[int] = mapped_column(Integer)
    quote: Mapped[str] = mapped_column(Text)

    node: Mapped[Node | None] = relationship(back_populates="evidences")
    relation: Mapped[Relation | None] = relationship(back_populates="evidences")
