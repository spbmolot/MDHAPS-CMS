"""Site-local form definitions, private submissions and short-lived anti-abuse state."""

from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType, TimestampMixin, UUIDMixin


class Form(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "forms"

    slug: Mapped[str] = mapped_column(String(63), unique=True)
    version: Mapped[int] = mapped_column(default=1)
    title: Mapped[dict] = mapped_column(JSONType)
    description: Mapped[dict] = mapped_column(JSONType)
    submit_label: Mapped[dict] = mapped_column(JSONType)
    fields: Mapped[list] = mapped_column(JSONType)
    channels: Mapped[list] = mapped_column(JSONType)
    published: Mapped[bool]
    views: Mapped[int] = mapped_column(default=0)


class Lead(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "form_leads"
    __table_args__ = (
        Index("ix_form_leads_queue", "form_id", "status", "created_at"),
        Index("ix_form_leads_created", "created_at", "id"),
    )

    # Snapshot the labels and choices that belonged to the submitted version.
    form_id: Mapped[str] = mapped_column(ForeignKey("forms.id"))
    form_slug: Mapped[str] = mapped_column(String(63))
    form_title: Mapped[dict] = mapped_column(JSONType)
    form_version: Mapped[int]
    fields: Mapped[list] = mapped_column(JSONType)
    locale: Mapped[str] = mapped_column(String(10))
    values: Mapped[dict] = mapped_column(JSONType)
    consent_at: Mapped[datetime]
    version: Mapped[int] = mapped_column(default=1)
    status: Mapped[str] = mapped_column(String(16), default="new")
    note: Mapped[str] = mapped_column(Text, default="")
    history: Mapped[list] = mapped_column(JSONType)


class LeadFile(Base, UUIDMixin):
    __tablename__ = "form_files"

    lead_id: Mapped[str] = mapped_column(
        ForeignKey("form_leads.id", ondelete="CASCADE"), index=True
    )
    key: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(160))
    size: Mapped[int]
    data: Mapped[bytes] = mapped_column(deferred=True)


class FormChallenge(Base):
    __tablename__ = "form_challenges"

    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    form_id: Mapped[str] = mapped_column(ForeignKey("forms.id", ondelete="CASCADE"))
    locale: Mapped[str] = mapped_column(String(10))
    version: Mapped[int]
    expires_at: Mapped[datetime] = mapped_column(index=True)


class FormRate(Base):
    __tablename__ = "form_rate_limits"

    # Includes a per-minute bucket and HMAC instead of a persistent visitor ID.
    bucket: Mapped[str] = mapped_column(String(64), primary_key=True)
    minute: Mapped[int] = mapped_column(index=True)
    attempts: Mapped[int]
