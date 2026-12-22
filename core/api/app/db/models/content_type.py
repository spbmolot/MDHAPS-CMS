"""Content type definitions stored in the database"""

from typing import Optional

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType, TimestampMixin, UUIDMixin


class ContentType(Base, UUIDMixin, TimestampMixin):
    """A stored content type.

    `name` is the stable machine key used by content rows and public URLs. It is
    deliberately not a foreign key target: plugin-provided types do not live in
    this table and old installations may contain content of unknown types.
    """

    __tablename__ = "content_types"

    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    icon: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    fields: Mapped[list[dict]] = mapped_column(JSONType, nullable=False, default=list)

    def __repr__(self) -> str:
        return f"<ContentType(id={self.id}, name={self.name})>"
