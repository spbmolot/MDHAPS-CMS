"""Plugin registry filled from the plugin host: manifest, availability, load error

Revision ID: 005
Revises: 004
Create Date: 2026-09-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision: str = "005"
down_revision: str | None = "004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("plugins", sa.Column("manifest", sa.JSON().with_variant(JSONB(), "postgresql"), nullable=True))
    op.add_column(
        "plugins",
        sa.Column("is_available", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.add_column("plugins", sa.Column("load_error", sa.Text(), nullable=True))


def downgrade() -> None:
    # batch: SQLite cannot drop columns in place
    with op.batch_alter_table("plugins") as batch:
        batch.drop_column("load_error")
        batch.drop_column("is_available")
        batch.drop_column("manifest")
