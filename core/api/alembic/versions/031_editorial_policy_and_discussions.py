"""Independent editorial approval and stable block discussion anchors."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "031"
down_revision: str | None = "030"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    table = op.create_table(
        "editorial_policy",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
    )
    op.bulk_insert(table, [{"id": 1, "enabled": False, "version": 1}])
    # The original snapshot remains authoritative for earlier, unanchored discussions.
    with op.batch_alter_table("editor_discussions") as batch:
        batch.add_column(sa.Column("block_id", sa.String(32), nullable=True))
        batch.add_column(sa.Column("block_suffix", sa.String(512), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("editor_discussions") as batch:
        batch.drop_column("block_suffix")
        batch.drop_column("block_id")
    op.drop_table("editorial_policy")
