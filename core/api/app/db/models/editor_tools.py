"""Private discussion threads anchored to immutable saved content snapshots."""

from datetime import datetime

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.datetimes import utc_now
from app.db.base import Base, TimestampMixin, UUIDMixin


class Discussion(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "editor_discussions"
    __table_args__ = (Index("ix_discussions_content", "content_id", "locale", "updated_at"),)

    content_id: Mapped[str] = mapped_column(ForeignKey("content.id", ondelete="CASCADE"))
    locale: Mapped[str] = mapped_column(String(10))
    source_version: Mapped[int]
    revision_id: Mapped[str | None]
    revision_number: Mapped[int | None]
    path: Mapped[str] = mapped_column(String(512))
    block_type: Mapped[str | None] = mapped_column(String(100))
    block_id: Mapped[str | None] = mapped_column(String(32))
    block_suffix: Mapped[str | None] = mapped_column(String(512))
    author: Mapped[str]
    body: Mapped[str] = mapped_column(Text)
    resolved_by: Mapped[str | None]
    resolved_at: Mapped[datetime | None]
    lock: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": lock}
    replies: Mapped[list["DiscussionReply"]] = relationship(
        "DiscussionReply", cascade="all, delete-orphan", order_by="DiscussionReply.sequence"
    )


class DiscussionReply(Base, UUIDMixin):
    __tablename__ = "editor_replies"
    __table_args__ = (Index("uq_editor_reply", "discussion_id", "sequence", unique=True),)

    discussion_id: Mapped[str] = mapped_column(
        ForeignKey("editor_discussions.id", ondelete="CASCADE")
    )
    sequence: Mapped[int]
    author: Mapped[str]
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
