"""Document, Sentence and Chunk tables (docs/DATA_MODEL.md; SQLAlchemy 2.x per DECISIONS §15.8)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def _now() -> datetime:
    return datetime.now(UTC)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str] = mapped_column(String)
    source_type: Mapped[str] = mapped_column(String)  # "pdf" | "text"
    filename: Mapped[str | None] = mapped_column(String, nullable=True)
    page_count: Mapped[int] = mapped_column(Integer, default=1)
    stats: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)

    sentences: Mapped[list[Sentence]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Sentence.ordinal",
    )
    chunks: Mapped[list[Chunk]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Chunk.ordinal",
    )


class Sentence(Base):
    __tablename__ = "sentences"
    __table_args__ = (Index("ix_sentences_document_ordinal", "document_id", "ordinal"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    ordinal: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)  # clean text, section numeral removed
    page: Mapped[int] = mapped_column(Integer)
    section_ref: Mapped[str | None] = mapped_column(String, nullable=True)  # "12.4.1.7" or "Art. 61"
    section_title: Mapped[str | None] = mapped_column(Text, nullable=True)  # "CAPITULO III / Habitaciones…"
    is_list_unit: Mapped[bool] = mapped_column(Boolean, default=False)  # introductory phrase + item
    list_intro: Mapped[str | None] = mapped_column(Text, nullable=True)  # trimmed intro (groups repetitive lists)
    # Flagged by `is_noise` (DECISIONS §2); never deleted. Noise is not labeled or trained on.
    is_noise: Mapped[bool] = mapped_column(Boolean, default=False)
    noise_reason: Mapped[str | None] = mapped_column(String, nullable=True)
    # Filled by the classifier (later days).
    predicted_label: Mapped[str | None] = mapped_column(String, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    sent_to_llm: Mapped[bool] = mapped_column(Boolean, default=True)

    document: Mapped[Document] = relationship(back_populates="sentences")


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (Index("ix_chunks_document_ordinal", "document_id", "ordinal"),)

    id: Mapped[str] = mapped_column(String, primary_key=True)  # same id as in Chroma
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    ordinal: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    sentence_start: Mapped[int] = mapped_column(Integer)  # sentence ordinals, inclusive
    sentence_end: Mapped[int] = mapped_column(Integer)
    page_start: Mapped[int] = mapped_column(Integer)
    page_end: Mapped[int] = mapped_column(Integer)
    section_title: Mapped[str | None] = mapped_column(Text, nullable=True)
    # False when every sentence is noise or OTHER with probability >= the classifier threshold (DECISIONS §3).
    sent_to_llm: Mapped[bool] = mapped_column(Boolean, default=True)

    document: Mapped[Document] = relationship(back_populates="chunks")
