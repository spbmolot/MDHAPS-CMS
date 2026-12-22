"""Library organization is independent of the physical upload paths."""

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDMixin


class MediaGroup(Base, UUIDMixin):
    """A named folder (one per media row) or a shared collection (many per row)."""

    __tablename__ = "media_groups"
    __table_args__ = (UniqueConstraint("kind", "name", name="uq_media_group_name"),)

    kind: Mapped[str] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(255))


class MediaCollectionItem(Base):
    __tablename__ = "media_collection_items"

    collection_id: Mapped[str] = mapped_column(
        ForeignKey("media_groups.id", ondelete="CASCADE"), primary_key=True
    )
    media_id: Mapped[str] = mapped_column(
        ForeignKey("media.id", ondelete="CASCADE"), primary_key=True, index=True
    )


class MediaFingerprint(Base):
    """Exact byte matches across original uploads, never across generated previews."""

    __tablename__ = "media_fingerprints"

    media_id: Mapped[str] = mapped_column(
        ForeignKey("media.id", ondelete="CASCADE"), primary_key=True
    )
    digest: Mapped[str] = mapped_column(String(64), index=True)
