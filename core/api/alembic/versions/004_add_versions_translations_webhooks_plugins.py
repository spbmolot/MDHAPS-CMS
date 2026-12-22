"""Add tables the initial migration missed: versions, i18n, webhooks, plugins

Revision ID: 004
Revises: 003
Create Date: 2026-09-26

Mirrors app/db/models (content_version, translation, webhook, plugin).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

# JSONB on PostgreSQL, JSON elsewhere (SQLite)
JSON_ = sa.JSON().with_variant(JSONB(), "postgresql")

from alembic import op

revision: str = "004"
down_revision: str | None = "003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "locales",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("code", sa.String(10), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("native_name", sa.String(100), nullable=False),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("direction", sa.String(3), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_locales_code", "locales", ["code"], unique=True)
    op.create_index("ix_locales_is_active", "locales", ["is_active"])

    op.create_table(
        "content_translations",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("content_id", sa.String(), nullable=False),
        sa.Column("locale_id", sa.String(), nullable=False),
        sa.Column("fields", JSON_, nullable=False),
        sa.Column("meta", JSON_, nullable=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("translated_by", sa.String(), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(["content_id"], ["content.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["locale_id"], ["locales.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["translated_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("content_id", "locale_id", name="uq_content_locale"),
    )
    op.create_index("ix_content_translations_content_id", "content_translations", ["content_id"])
    op.create_index("ix_content_translations_locale_id", "content_translations", ["locale_id"])
    op.create_index("ix_content_translations_status", "content_translations", ["status"])

    op.create_table(
        "content_versions",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("content_id", sa.String(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("content_type_id", sa.String(100), nullable=False),
        sa.Column("slug", sa.String(255), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("fields", JSON_, nullable=False),
        sa.Column("meta", JSON_, nullable=True),
        sa.Column("change_type", sa.String(20), nullable=False),
        sa.Column("change_summary", sa.Text(), nullable=True),
        sa.Column("created_by", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["content_id"], ["content.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_content_versions_content_id", "content_versions", ["content_id"])
    op.create_index("ix_content_versions_created_at", "content_versions", ["created_at"])
    op.create_index("ix_content_versions_created_by", "content_versions", ["created_by"])

    op.create_table(
        "webhooks",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("secret", sa.String(64), nullable=False),
        sa.Column("events", JSON_, nullable=False),
        sa.Column("filters", JSON_, nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("failure_count", sa.Integer(), nullable=False),
        sa.Column("last_failure_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("extra_data", JSON_, nullable=True),
        sa.Column("created_by", sa.String(), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_webhooks_created_by", "webhooks", ["created_by"])
    op.create_index("ix_webhooks_is_active", "webhooks", ["is_active"])

    op.create_table(
        "webhook_deliveries",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("webhook_id", sa.String(), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("event_id", sa.String(100), nullable=False),
        sa.Column("payload", JSON_, nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column("response_body", sa.Text(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("first_attempted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_attempted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["webhook_id"], ["webhooks.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_webhook_deliveries_webhook_id", "webhook_deliveries", ["webhook_id"])
    op.create_index("ix_webhook_deliveries_event_type", "webhook_deliveries", ["event_type"])
    op.create_index("ix_webhook_deliveries_event_id", "webhook_deliveries", ["event_id"])
    op.create_index("ix_webhook_deliveries_status", "webhook_deliveries", ["status"])
    op.create_index("ix_webhook_deliveries_created_at", "webhook_deliveries", ["created_at"])
    op.create_index("ix_webhook_deliveries_next_retry_at", "webhook_deliveries", ["next_retry_at"])
    op.create_index(
        "ix_webhook_deliveries_webhook_status", "webhook_deliveries", ["webhook_id", "status"]
    )

    op.create_table(
        "plugins",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("slug", sa.String(100), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("icon", sa.String(50), nullable=True),
        sa.Column("version", sa.String(50), nullable=False),
        sa.Column("author", sa.String(200), nullable=True),
        sa.Column("homepage", sa.String(500), nullable=True),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("is_system", sa.Boolean(), nullable=False),
        sa.Column("settings", JSON_, nullable=False),
        sa.Column("settings_schema", JSON_, nullable=True),
        sa.Column("hooks", JSON_, nullable=False),
        sa.Column("permissions", JSON_, nullable=False),
        sa.Column("installed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_enabled_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_plugins_slug", "plugins", ["slug"], unique=True)
    op.create_index("ix_plugins_is_enabled", "plugins", ["is_enabled"])


def downgrade() -> None:
    # Indexes go away with their tables
    op.drop_table("plugins")
    op.drop_table("webhook_deliveries")
    op.drop_table("webhooks")
    op.drop_table("content_versions")
    op.drop_table("content_translations")
    op.drop_table("locales")
