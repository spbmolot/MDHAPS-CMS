"""SQLAlchemy ORM models"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONType, TimestampMixin, UUIDMixin

if TYPE_CHECKING:  # string annotations below, resolved by the SQLAlchemy registry
    from app.db.models.comment import Comment
    from app.db.models.content_version import ContentVersion
    from app.db.models.editor_tools import Discussion
    from app.db.models.editorial import EditorialRevision
    from app.db.models.translation import ContentTranslation


class Role(Base, UUIDMixin):
    """Role model for RBAC"""

    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    permissions: Mapped[list[str]] = mapped_column(
        JSONType, nullable=False, default=list, server_default=text("'[]'")
    )

    # Relationships
    users: Mapped[list["User"]] = relationship("User", back_populates="role")

    def __repr__(self) -> str:
        return f"<Role(id={self.id}, name={self.name})>"


class User(Base, UUIDMixin, TimestampMixin):
    """User model"""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    first_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    accent_color: Mapped[str | None] = mapped_column(String(7), nullable=True)
    theme: Mapped[str | None] = mapped_column(String(5), nullable=True)
    locale: Mapped[str | None] = mapped_column(String(2), nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False, server_default=text("true")
    )
    email_verified: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, server_default=text("false")
    )
    last_login: Mapped[datetime | None] = mapped_column(nullable=True)

    # Foreign Keys
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id"), nullable=False, index=True)

    # Relationships
    role: Mapped["Role"] = relationship("Role", back_populates="users")
    content: Mapped[list["Content"]] = relationship(
        "Content", foreign_keys="Content.created_by", back_populates="creator"
    )
    media: Mapped[list["Media"]] = relationship("Media", back_populates="uploader")

    __table_args__ = (
        Index("ix_users_email_username", "email", "username"),
        Index("ix_users_is_active", "is_active"),
    )

    def __repr__(self) -> str:
        return f"<User(id={self.id}, email={self.email}, username={self.username})>"


class Content(Base, UUIDMixin, TimestampMixin):
    """Content model"""

    __tablename__ = "content"

    content_type_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="draft", server_default=text("'draft'"), index=True
    )  # draft, published
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False, server_default=text("1"))
    # Include the previously read version in the WHERE clause of ORM writes.
    # Each content mutation explicitly increments it once, alongside its snapshot.
    __mapper_args__ = {"version_id_col": version, "version_id_generator": False}
    fields: Mapped[dict] = mapped_column(
        JSONType, nullable=False, default=dict, server_default=text("'{}'")
    )
    meta: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(nullable=True, index=True)
    publish_at: Mapped[datetime | None] = mapped_column(nullable=True, index=True)
    unpublish_at: Mapped[datetime | None] = mapped_column(nullable=True, index=True)

    # Tenant/Site for multi-tenancy and partitioning
    tenant_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)

    # Foreign Keys
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    updated_by: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)

    # Relationships
    creator: Mapped["User"] = relationship("User", foreign_keys=[created_by])
    updater: Mapped["User"] = relationship("User", foreign_keys=[updated_by])
    versions: Mapped[list["ContentVersion"]] = relationship(
        "ContentVersion", back_populates="content", cascade="all, delete-orphan"
    )
    translations: Mapped[list["ContentTranslation"]] = relationship(
        "ContentTranslation", back_populates="content", cascade="all, delete-orphan"
    )
    comments: Mapped[list["Comment"]] = relationship("Comment", cascade="all, delete-orphan")
    discussions: Mapped[list["Discussion"]] = relationship("Discussion", cascade="all, delete-orphan")
    revisions: Mapped[list["EditorialRevision"]] = relationship("EditorialRevision", cascade="all, delete-orphan")

    __table_args__ = (
        # Composite indexes
        Index("ix_content_type_status", "content_type_id", "status"),
        Index("ix_content_type_slug", "content_type_id", "slug", unique=True),
        Index("ix_content_tenant_type", "tenant_id", "content_type_id"),
    )

    def __repr__(self) -> str:
        return f"<Content(id={self.id}, type={self.content_type_id}, slug={self.slug})>"


# Stable editor order, including ties. The count can use ix_content_type_status.
Index("ix_content_editor_order", Content.content_type_id, Content.created_at.desc(), Content.id)

# The same key supports the undated posts range (published_at IS NULL).
Index(
    "ix_content_post_order",
    Content.content_type_id,
    Content.status,
    Content.published_at.desc(),
    Content.created_at.desc(),
    Content.id,
)


class Media(Base, UUIDMixin, TimestampMixin):
    """Media model"""

    __tablename__ = "media"

    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    # Unique index, as the initial migration creates it
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False, unique=True, index=True)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    folder: Mapped[str | None] = mapped_column(String(255), nullable=True)
    alt_text: Mapped[str | None] = mapped_column(String(500), nullable=True)
    caption: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    duration: Mapped[float | None] = mapped_column(nullable=True)
    focal_point: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    variants: Mapped[list[dict]] = mapped_column(
        JSONType, nullable=False, default=list, server_default=text("'[]'")
    )

    # Foreign Keys
    uploaded_by: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)

    # Relationships
    uploader: Mapped["User"] = relationship("User", back_populates="media")

    __table_args__ = (
        Index("ix_media_mime_type", "mime_type"),
        Index("ix_media_folder", "folder"),
        Index("ix_media_url", "url"),
    )

    def __repr__(self) -> str:
        return f"<Media(id={self.id}, filename={self.filename}, mime_type={self.mime_type})>"
