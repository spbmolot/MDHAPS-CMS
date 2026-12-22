"""catalog change tracking

Revision ID: 025
Revises: 024
Create Date: 2026-12-22 09:45:13.160330+00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.db import catalog_ddl_v1

# revision identifiers, used by Alembic.
revision: str = "025"
down_revision: str | None = "024"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "catalog_changes",
        sa.Column("content_id", sa.String(), nullable=False),
        sa.Column("revision", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("content_id"),
    )
    with op.batch_alter_table("catalog_changes", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_catalog_changes_revision"), ["revision"], unique=False)

    catalog_ddl_v1.install(op.get_bind())


def downgrade() -> None:
    catalog_ddl_v1.uninstall(op.get_bind())

    with op.batch_alter_table("catalog_changes", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_catalog_changes_revision"))

    op.drop_table("catalog_changes")
