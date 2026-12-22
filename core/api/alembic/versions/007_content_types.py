"""Content types in the database

Revision ID: 007
Revises: 006
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

# JSONB on PostgreSQL, JSON elsewhere (SQLite)
JSON_ = sa.JSON().with_variant(JSONB(), "postgresql")

revision: str = "007"
down_revision: str | None = "006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

POST_ID = "00000000-0000-4000-8000-000000000001"
PAGE_ID = "00000000-0000-4000-8000-000000000002"

POST_FIELDS = [
    {"name": "title", "type": "text", "label": "Title", "required": True},
    {"name": "excerpt", "type": "textarea", "label": "Excerpt", "required": False},
    {"name": "body", "type": "richtext", "label": "Content", "required": True},
    {"name": "featured_image", "type": "image", "label": "Featured Image", "required": False},
    {"name": "author", "type": "text", "label": "Author", "required": False},
    {"name": "tags", "type": "text", "label": "Tags (comma-separated)", "required": False},
]
PAGE_FIELDS = [
    {"name": "title", "type": "text", "label": "Title", "required": True},
    {"name": "body", "type": "richtext", "label": "Content", "required": True},
    {"name": "meta_description", "type": "textarea", "label": "Meta Description", "required": False},
]


def upgrade() -> None:
    op.create_table(
        "content_types",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("label", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("icon", sa.String(50), nullable=True),
        sa.Column("fields", JSON_, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_content_types_name", "content_types", ["name"], unique=True)

    table = sa.table(
        "content_types",
        sa.column("id", sa.String),
        sa.column("name", sa.String),
        sa.column("label", sa.String),
        sa.column("description", sa.Text),
        sa.column("icon", sa.String),
        sa.column("fields", JSON_),
    )
    if op.get_bind().execute(sa.text("SELECT 1 FROM content_types LIMIT 1")).first() is None:
        op.bulk_insert(
            table,
            [
                {
                    "id": POST_ID,
                    "name": "post",
                    "label": "Post",
                    "description": "Blog posts and articles",
                    "icon": "\U0001F4DD",
                    "fields": POST_FIELDS,
                },
                {
                    "id": PAGE_ID,
                    "name": "page",
                    "label": "Page",
                    "description": "Static pages",
                    "icon": "\U0001F4C4",
                    "fields": PAGE_FIELDS,
                },
            ],
        )


def downgrade() -> None:
    op.drop_table("content_types")
