"""Plugin model for extensibility system"""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDMixin, JSONType


class Plugin(Base, UUIDMixin, TimestampMixin):
    """
    Registry of the plugins the plugin host (core/plugin-host) reported.

    The code lives in plugins/<slug> on the server; here are only what the
    admin controls (enabled, settings) and a copy of the manifest.
    """

    __tablename__ = "plugins"

    # Plugin identifier (unique, e.g., "seo-optimizer")
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)

    # Display info
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    icon: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # Emoji or icon class

    # Version info
    version: Mapped[str] = mapped_column(String(50), nullable=False, default="1.0.0")
    author: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    homepage: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Status
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_system: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # Built-in plugins

    # Configuration
    settings: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    settings_schema: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)  # JSON Schema for settings

    # Hooks this plugin subscribes to
    hooks: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)

    # Permissions required
    permissions: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)

    # What the plugin host reported last: routes, content types, extra fields
    manifest: Mapped[Optional[dict]] = mapped_column(JSONType, nullable=True)

    # False when the plugin folder is gone from the server (kept to keep its settings)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"), nullable=False)

    # Why the plugin host could not load it (bad plugin.json, syntax error, ...)
    load_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Installation info
    installed_at: Mapped[datetime] = mapped_column(default=lambda: datetime.now(timezone.utc), nullable=False)
    last_enabled_at: Mapped[Optional[datetime]] = mapped_column(nullable=True)

    def __repr__(self) -> str:
        return f"<Plugin(slug={self.slug}, enabled={self.is_enabled})>"
