"""Immutable editorial snapshots. Only workflow metadata changes after insertion."""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.datetimes import utc_now
from app.db.base import Base, JSONType, UUIDMixin


class EditorialRevision(Base, UUIDMixin):
    __tablename__ = "editorial_revisions"
    __table_args__ = (
        Index("uq_editorial_number", "content_id", "number", unique=True),
        Index("ix_editorial_due", "state", "publish_at"),
    )

    content_id: Mapped[str] = mapped_column(ForeignKey("content.id", ondelete="CASCADE"))
    number: Mapped[int]
    base_version: Mapped[int]
    lock: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": lock}
    state: Mapped[str] = mapped_column(String(24), default="editing")
    data: Mapped[dict] = mapped_column(JSONType)
    author: Mapped[str]
    assignee: Mapped[str | None]
    reviewer: Mapped[str | None]
    note: Mapped[str | None] = mapped_column(Text)
    scheduled_by: Mapped[str | None]
    publish_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_version: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
