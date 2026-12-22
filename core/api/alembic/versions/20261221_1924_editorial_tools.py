"""media groups editorial discussions and sandboxes

Revision ID: 024
Revises: 023
Create Date: 2026-12-21 19:24:01.285140+00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "024"
down_revision: str | None = "023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "content_sandboxes",
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("created_by", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "media_groups",
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("id", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("kind", "name", name="uq_media_group_name"),
    )
    op.create_table(
        "sandbox_entries",
        sa.Column("sandbox_id", sa.String(), nullable=False),
        sa.Column("content_id", sa.String(), nullable=False),
        sa.Column("kind", sa.String(length=100), nullable=False),
        sa.Column("slug", sa.String(length=255), nullable=False),
        sa.Column("base_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column(
            "original",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "fields",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=False,
        ),
        sa.Column("state", sa.String(length=20), nullable=False),
        sa.Column("lock", sa.Integer(), nullable=False),
        sa.Column("edited_by", sa.String(), nullable=True),
        sa.Column("approved_by", sa.String(), nullable=True),
        sa.Column("applied_by", sa.String(), nullable=True),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["sandbox_id"], ["content_sandboxes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("sandbox_id", "content_id", name="uq_sandbox_content"),
    )
    op.create_table(
        "editor_discussions",
        sa.Column("content_id", sa.String(), nullable=False),
        sa.Column("locale", sa.String(length=10), nullable=False),
        sa.Column("source_version", sa.Integer(), nullable=False),
        sa.Column("revision_id", sa.String(), nullable=True),
        sa.Column("revision_number", sa.Integer(), nullable=True),
        sa.Column("path", sa.String(length=512), nullable=False),
        sa.Column("block_type", sa.String(length=100), nullable=True),
        sa.Column("author", sa.String(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("resolved_by", sa.String(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("lock", sa.Integer(), nullable=False),
        sa.Column("id", sa.String(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["content_id"], ["content.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("editor_discussions", schema=None) as batch_op:
        batch_op.create_index(
            "ix_discussions_content", ["content_id", "locale", "updated_at"], unique=False
        )

    op.create_table(
        "media_collection_items",
        sa.Column("collection_id", sa.String(), nullable=False),
        sa.Column("media_id", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["collection_id"], ["media_groups.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["media_id"], ["media.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("collection_id", "media_id"),
    )
    with op.batch_alter_table("media_collection_items", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_media_collection_items_media_id"), ["media_id"], unique=False
        )

    op.create_table(
        "media_fingerprints",
        sa.Column("media_id", sa.String(), nullable=False),
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(["media_id"], ["media.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("media_id"),
    )
    with op.batch_alter_table("media_fingerprints", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_media_fingerprints_digest"), ["digest"], unique=False)

    op.create_table(
        "editor_replies",
        sa.Column("discussion_id", sa.String(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("author", sa.String(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["discussion_id"], ["editor_discussions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("editor_replies", schema=None) as batch_op:
        batch_op.create_index("uq_editor_reply", ["discussion_id", "sequence"], unique=True)


def downgrade() -> None:
    op.drop_table("editor_replies")
    op.drop_table("media_fingerprints")
    op.drop_table("media_collection_items")
    op.drop_table("editor_discussions")
    op.drop_table("sandbox_entries")
    op.drop_table("media_groups")
    op.drop_table("content_sandboxes")
