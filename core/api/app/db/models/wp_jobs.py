"""Durable transfer receipts. No source HTML, authorization tokens or private bytes."""

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.datetimes import utc_now
from app.db.base import Base, JSONType


class WordPressJob(Base):
    __tablename__ = "wordpress_jobs"
    __table_args__ = (Index("ix_wp_owner_date", "owner", "created_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    owner: Mapped[str]
    active_owner: Mapped[str | None] = mapped_column(unique=True)
    stage_id: Mapped[str] = mapped_column(String(32), unique=True)
    site: Mapped[str] = mapped_column(Text)
    wp_type: Mapped[str]
    media: Mapped[bool]
    batch_size: Mapped[int]
    status: Mapped[str] = mapped_column(default="running")
    phase: Mapped[str] = mapped_column(default="inventory")
    error: Mapped[str] = mapped_column(default="")
    generation: Mapped[int] = mapped_column(default=1)
    revision: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": revision}
    scan: Mapped[int] = mapped_column(default=1)
    cursor: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    processed: Mapped[int] = mapped_column(default=0)
    total: Mapped[int] = mapped_column(default=0)
    batches: Mapped[int] = mapped_column(default=0)
    requests: Mapped[int] = mapped_column(default=0)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now)


class WordPressRecord(Base):
    __tablename__ = "wordpress_records"
    __table_args__ = (Index("ix_wp_record_state", "job_id", "state"),)

    job_id: Mapped[str] = mapped_column(
        ForeignKey("wordpress_jobs.id", ondelete="CASCADE"), primary_key=True
    )
    kind: Mapped[str] = mapped_column(primary_key=True)
    wp_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    seen: Mapped[int]
    source_url: Mapped[str] = mapped_column(Text)
    alias: Mapped[str] = mapped_column(Text, default="")
    slug: Mapped[str] = mapped_column(default="")
    observed: Mapped[str] = mapped_column(default="")
    target_url: Mapped[str] = mapped_column(default="")
    content_id: Mapped[str] = mapped_column(default="")
    baseline: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)
    state: Mapped[str]
    reason: Mapped[str] = mapped_column(default="")
    links: Mapped[list[str]] = mapped_column(JSONType, default=list)
    images: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict)


class WordPressBatch(Base):
    __tablename__ = "wordpress_batches"

    job_id: Mapped[str] = mapped_column(
        ForeignKey("wordpress_jobs.id", ondelete="CASCADE"), primary_key=True
    )
    number: Mapped[int] = mapped_column(primary_key=True)
    phase: Mapped[str]
    collection: Mapped[str]
    page: Mapped[int]
    first_id: Mapped[int] = mapped_column(BigInteger)
    last_id: Mapped[int] = mapped_column(BigInteger)
    counts: Mapped[dict[str, int]] = mapped_column(JSONType)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)
