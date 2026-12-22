"""Translation model for i18n support"""

from typing import TYPE_CHECKING, Optional

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin, JSONType

if TYPE_CHECKING:  # string annotations below, resolved by the SQLAlchemy registry
    from app.db.core_models import Content, User


class Locale(Base, UUIDMixin):
    """
    Supported locales/languages.
    """

    __tablename__ = "locales"

    code: Mapped[str] = mapped_column(String(10), unique=True, nullable=False, index=True)  # e.g., "en", "ru", "de"
    name: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g., "English", "Русский"
    native_name: Mapped[str] = mapped_column(String(100), nullable=False)  # e.g., "English", "Русский"
    is_default: Mapped[bool] = mapped_column(default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False, index=True)
    direction: Mapped[str] = mapped_column(String(3), default="ltr", nullable=False)  # ltr or rtl

    # Relationships
    translations: Mapped[list["ContentTranslation"]] = relationship(
        "ContentTranslation", back_populates="locale", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Locale(code={self.code}, name={self.name})>"


class ContentTranslation(Base, UUIDMixin, TimestampMixin):
    """
    Translation of content fields for a specific locale.
    """

    __tablename__ = "content_translations"

    # Independent of the source article: different locales can be edited in parallel.
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False, server_default=text("1"))
    __mapper_args__ = {"version_id_col": version, "version_id_generator": False}
    source_version: Mapped[int | None]

    # Reference to original content
    content_id: Mapped[str] = mapped_column(
        ForeignKey("content.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Locale
    locale_id: Mapped[str] = mapped_column(
        ForeignKey("locales.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # Translated fields (same structure as content.fields)
    fields: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)

    # Translated meta
    meta: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    # Translation status
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="draft", index=True
    )  # draft, review, published

    # Translation progress (0-100)
    progress: Mapped[int] = mapped_column(default=0, nullable=False)

    # Who translated
    translated_by: Mapped[Optional[str]] = mapped_column(
        ForeignKey("users.id"),
        nullable=True,
    )

    # Relationships
    content: Mapped["Content"] = relationship("Content", back_populates="translations")
    locale: Mapped["Locale"] = relationship("Locale", back_populates="translations")
    translator: Mapped[Optional["User"]] = relationship("User", foreign_keys=[translated_by])

    __table_args__ = (
        UniqueConstraint("content_id", "locale_id", name="uq_content_locale"),
    )

    def __repr__(self) -> str:
        return f"<ContentTranslation(content_id={self.content_id}, locale_id={self.locale_id})>"
