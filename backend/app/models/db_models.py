from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _new_id() -> str:
    return str(uuid.uuid4())[:12]


class DesignRecord(Base):
    __tablename__ = "designs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    brief_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    standards_track: Mapped[str] = mapped_column(String(16), default="IEC", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="Draft", nullable=False)
    current_revision: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    # Structured engineering snapshots
    spec_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    clarification_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    calculation_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    selection_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    compatibility_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    rules_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    layout_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    verification_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    report_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    revisions: Mapped[list["DesignRevision"]] = relationship(
        "DesignRevision",
        back_populates="design",
        cascade="all, delete-orphan",
        order_by="DesignRevision.revision_number.desc()",
    )


class DesignRevision(Base):
    __tablename__ = "design_revisions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    design_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("designs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    change_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    actor: Mapped[str] = mapped_column(String(120), default="System", nullable=False)
    reviewer_comments: Mapped[str] = mapped_column(Text, default="", nullable=False)

    spec_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    calculation_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    selection_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    rules_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    verification_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)

    design: Mapped[DesignRecord] = relationship("DesignRecord", back_populates="revisions")


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_new_id)
    run_name: Mapped[str] = mapped_column(String(160), nullable=False)
    mode: Mapped[str] = mapped_column(String(40), default="deterministic", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    summary_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    cases_json: Mapped[list] = mapped_column(JSON, nullable=False)
