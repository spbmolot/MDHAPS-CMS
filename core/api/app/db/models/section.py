"""Named snapshots shared by page editors."""
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, JSONType, UUIDMixin


class Section(Base, UUIDMixin):
    __tablename__ = "page_sections"

    name: Mapped[str] = mapped_column(String(100), unique=True)
    block: Mapped[dict] = mapped_column(JSONType)
