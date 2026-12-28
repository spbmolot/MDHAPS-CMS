"""Separate copies of source fields. A missing production original is a conflict."""

from datetime import datetime

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.datetimes import utc_now
from app.db.base import Base, JSONType, UUIDMixin


class ImportedSource(Base):
    """Private source identities survive editing and renaming a migrated draft."""

    __tablename__ = "imported_sources"

    source_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    content_id: Mapped[str] = mapped_column(
        ForeignKey("content.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class ContentSandbox(Base, UUIDMixin):
    __tablename__ = "content_sandboxes"

    name: Mapped[str] = mapped_column(String(100))
    created_by: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(default=utc_now)


class SandboxEntry(Base, UUIDMixin):
    __tablename__ = "sandbox_entries"
    __table_args__ = (UniqueConstraint("sandbox_id", "content_id", name="uq_sandbox_content"),)

    sandbox_id: Mapped[str] = mapped_column(ForeignKey("content_sandboxes.id", ondelete="CASCADE"))
    content_id: Mapped[str]
    kind: Mapped[str] = mapped_column(String(100))
    slug: Mapped[str] = mapped_column(String(255))
    base_version: Mapped[int]
    status: Mapped[str] = mapped_column(String(20))
    original: Mapped[dict] = mapped_column(JSONType)
    fields: Mapped[dict] = mapped_column(JSONType)
    state: Mapped[str] = mapped_column(String(20), default="clean")
    lock: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": lock}

    edited_by: Mapped[str | None]
    approved_by: Mapped[str | None]
    applied_by: Mapped[str | None]
    applied_at: Mapped[datetime | None]
