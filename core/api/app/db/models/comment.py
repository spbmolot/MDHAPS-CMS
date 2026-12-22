"""Moderated, plain-text comments attached to the stable content ID."""

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin


class Comment(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "comments"
    __table_args__ = (
        Index("ix_comments_thread", "content_id", "status", "created_at", "id"),
        Index("ix_comments_moderation", "status", "created_at", "id"),
    )

    content_id: Mapped[str] = mapped_column(ForeignKey("content.id", ondelete="CASCADE"))
    author: Mapped[str] = mapped_column(String(80))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending", server_default="pending")
