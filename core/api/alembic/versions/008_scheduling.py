"""Scheduled publication timestamps

Revision ID: 008
Revises: 007
Create Date: 2026-12-03

Adds publish_at/unpublish_at to content and lets scheduler-written versions
use created_by=NULL as the system actor.
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "008"
down_revision: str | None = "007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("content", sa.Column("publish_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("content", sa.Column("unpublish_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_content_publish_at", "content", ["publish_at"])
    op.create_index("ix_content_unpublish_at", "content", ["unpublish_at"])

    with op.batch_alter_table("content_versions") as batch_op:
        batch_op.alter_column("created_by", existing_type=sa.String(), nullable=True)


def downgrade() -> None:
    with op.batch_alter_table("content_versions") as batch_op:
        batch_op.alter_column("created_by", existing_type=sa.String(), nullable=False)

    op.drop_index("ix_content_unpublish_at", table_name="content")
    op.drop_index("ix_content_publish_at", table_name="content")
    with op.batch_alter_table("content") as batch_op:
        batch_op.drop_column("unpublish_at")
        batch_op.drop_column("publish_at")
