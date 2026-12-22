"""editor page order

Revision ID: 026
Revises: 025
Create Date: 2026-12-22 09:55:56.904620+00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "026"
down_revision: str | None = "025"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index(
        "ix_content_editor_order",
        "content",
        ["content_type_id", sa.text("created_at DESC"), "id"],
        unique=False,
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_index("ix_content_editor_order", table_name="content")
