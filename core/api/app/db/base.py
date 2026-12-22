"""Base class for SQLAlchemy models"""

from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import JSON, DateTime, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# JSONB on PostgreSQL (what the migrations create; GIN-indexable), JSON elsewhere
JSONType = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models"""

    # Every datetime column is TIMESTAMP WITH TIME ZONE on PostgreSQL, as the
    # migrations create them. Such columns accept both naive (UTC) and aware
    # datetimes; plain TIMESTAMP rejects aware ones.
    type_annotation_map = {datetime: DateTime(timezone=True)}


class TimestampMixin:
    """Mixin for created_at and updated_at timestamps"""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class UUIDMixin:
    """Mixin for UUID primary key"""

    id: Mapped[str] = mapped_column(
        primary_key=True, default=lambda: str(uuid4()), nullable=False
    )
