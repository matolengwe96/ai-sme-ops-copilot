from __future__ import annotations

from datetime import datetime, timezone
import uuid

from sqlalchemy import DateTime, Float, ForeignKey, Integer, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class TriageItem(Base):
    __tablename__ = "triage_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    item_type: Mapped[str] = mapped_column(String(64), nullable=False)
    customer_name: Mapped[str] = mapped_column(String(255), nullable=False)
    customer_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    caller_phone: Mapped[str | None] = mapped_column(String(64), nullable=True)
    urgency: Mapped[str] = mapped_column(String(32), nullable=False, default="normal")
    service_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    property_sqft: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quoted_price_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    floor_price_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    discount_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.9)
    draft_subject: Mapped[str | None] = mapped_column(String(255), nullable=True)
    draft_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    qa_status: Mapped[str] = mapped_column(String(64), nullable=False, default="ready_for_approval")
    flag_reasons: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    audits: Mapped[list[ApprovalAudit]] = relationship(
        back_populates="triage_item",
        cascade="all, delete-orphan",
    )


class ApprovalAudit(Base):
    __tablename__ = "approval_audits"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    triage_item_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("triage_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer: Mapped[str] = mapped_column(String(128), nullable=False)
    decision: Mapped[str] = mapped_column(String(64), nullable=False)
    previous_price_usd: Mapped[float] = mapped_column(Float, nullable=False)
    final_price_usd: Mapped[float] = mapped_column(Float, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    triage_item: Mapped[TriageItem] = relationship(back_populates="audits")