"""Content version model for tracking history"""

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDMixin, JSONType

if TYPE_CHECKING:  # string annotations below, resolved by the SQLAlchemy registry
    from app.db.core_models import Content, User


class ContentVersion(Base, UUIDMixin):
    """
    Content version for tracking changes history.
    Each update to content creates a new version record.
    """

    __tablename__ = "content_versions"
    __table_args__ = (
        Index("uq_content_versions_content_version", "content_id", "version", unique=True),
    )

    # Reference to content
    content_id: Mapped[str] = mapped_column(
        ForeignKey("content.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Version number (1, 2, 3, ...)
    version: Mapped[int] = mapped_column(Integer, nullable=False)

    # Snapshot of content at this version
    content_type_id: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    fields: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    meta: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    # Change metadata
    change_type: Mapped[str] = mapped_column(
        String(20), nullable=False, default="update"
    )  # create, update, publish, unpublish
    change_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Who made the change
    created_by: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    # Relationships
    content: Mapped["Content"] = relationship("Content", back_populates="versions")
    author: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by])

    def __repr__(self) -> str:
        return f"<ContentVersion(content_id={self.content_id}, version={self.version})>"
