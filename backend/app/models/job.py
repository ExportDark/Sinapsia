"""Processing job of a document (DECISIONS §1; stages and progress in docs/ARCHITECTURE.md)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from .document import Base, _now

JOB_STATUSES = ("pending", "processing", "done", "error")


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_document", "document_id"),
        Index("ix_jobs_document_created", "document_id", "created_at"),  # the latest job of each document
        # at most one job in flight per document: the check of "still processing" and the insert of a new job are
        # not atomic, this makes two quick retries (or a retry racing a delete) fail cleanly instead of running twice
        Index(
            "uq_jobs_active_document",
            "document_id",
            unique=True,
            sqlite_where=text("status IN ('pending', 'processing')"),
        ),
    )

    id: Mapped[str] = mapped_column(String, primary_key=True)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String, default="pending")
    stage: Mapped[str | None] = mapped_column(String, nullable=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)  # 0-100
    error: Mapped[str | None] = mapped_column(Text, nullable=True)  # message only, never secrets
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_now, onupdate=_now)
