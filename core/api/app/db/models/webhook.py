"""Webhook models"""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin, JSONType

if TYPE_CHECKING:  # string annotations below, resolved by the SQLAlchemy registry
    from app.db.core_models import User


class Webhook(Base, UUIDMixin, TimestampMixin):
    """Webhook subscription"""

    __tablename__ = "webhooks"

    # URL to send events to
    url: Mapped[str] = mapped_column(String(500), nullable=False)

    # Secret for HMAC signature
    secret: Mapped[str] = mapped_column(String(64), nullable=False)

    # Events to listen to (e.g., ["content.created", "content.updated"])
    events: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)

    # Optional filters (e.g., {"content_type": "article"})
    filters: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Failure tracking
    failure_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_failure_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    last_success_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)

    # Metadata
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extra_data: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    # Owner
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)

    # Relationships
    creator: Mapped["User"] = relationship("User", foreign_keys=[created_by])
    deliveries: Mapped[list["WebhookDelivery"]] = relationship(
        "WebhookDelivery", back_populates="webhook", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_webhooks_is_active", "is_active"),
    )

    def __repr__(self) -> str:
        return f"<Webhook(id={self.id}, url={self.url}, active={self.is_active})>"


class WebhookDelivery(Base, UUIDMixin):
    """Webhook delivery attempt"""

    __tablename__ = "webhook_deliveries"

    webhook_id: Mapped[str] = mapped_column(ForeignKey("webhooks.id"), nullable=False, index=True)

    # Event details
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    event_id: Mapped[str] = mapped_column(String(100), nullable=False)  # Idempotency key
    payload: Mapped[dict] = mapped_column(JSONType, nullable=False)

    # Delivery info
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pending", index=True
    )  # pending, success, failed, retrying

    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3, nullable=False)

    # Response
    status_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    response_body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Timing
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow, nullable=False, index=True)
    first_attempted_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    last_attempted_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)
    next_retry_at: Mapped[Optional[datetime]] = mapped_column(nullable=True, index=True)

    # Relationships
    webhook: Mapped["Webhook"] = relationship("Webhook", back_populates="deliveries")

    __table_args__ = (
        Index("ix_webhook_deliveries_webhook_status", "webhook_id", "status"),
        Index("ix_webhook_deliveries_event_id", "event_id"),
    )

    def __repr__(self) -> str:
        return f"<WebhookDelivery(id={self.id}, webhook_id={self.webhook_id}, status={self.status})>"
