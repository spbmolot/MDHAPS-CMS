"""Durable, transactional work for the search index and the theme cache."""
from datetime import datetime

from sqlalchemy import Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.datetimes import utc_now
from app.db.base import Base, JSONType, UUIDMixin


class SyncJob(Base, UUIDMixin):
    __tablename__ = "sync_jobs"
    __table_args__ = (Index("ix_sync_due", "channel", "due_at"),)

    channel: Mapped[str] = mapped_column(String(16))
    payload: Mapped[dict] = mapped_column(JSONType)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    due_at: Mapped[datetime] = mapped_column(default=utc_now)
    attempts: Mapped[int] = mapped_column(default=0)
    last_error: Mapped[str | None] = mapped_column(String(100))
    # Only a claimed job occupies a channel. NULLs don't conflict on either DB.
    active_channel: Mapped[str | None] = mapped_column(String(16), unique=True)
    lease_id: Mapped[str | None] = mapped_column(String(36))
