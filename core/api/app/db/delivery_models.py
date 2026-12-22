"""Durable per-channel form notifications. No duplicate lead data or credentials."""

from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.datetimes import utc_now
from app.db.base import Base, TimestampMixin, UUIDMixin


class FormDelivery(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "form_deliveries"
    __table_args__ = (
        UniqueConstraint("lead_id", "channel", name="uq_form_deliveries_lead_channel"),
        Index("ix_form_deliveries_due", "status", "next_attempt_at"),
    )

    lead_id: Mapped[str] = mapped_column(ForeignKey("form_leads.id", ondelete="CASCADE"))
    channel: Mapped[str] = mapped_column(String(16))
    destination: Mapped[str] = mapped_column(String(64))  # Routing fingerprint only
    status: Mapped[str] = mapped_column(String(16), default="pending")
    attempts: Mapped[int] = mapped_column(default=0)
    next_attempt_at: Mapped[datetime | None] = mapped_column(default=utc_now)
    error: Mapped[str | None] = mapped_column(String(40))
