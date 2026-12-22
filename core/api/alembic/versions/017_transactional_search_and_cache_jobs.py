"""transactional search and cache jobs

Revision ID: 017
Revises: 016
Create Date: 2026-12-18 13:22:29.594517+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "017"
down_revision: Union[str, None] = "016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "sync_jobs",
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column(
            "payload",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("last_error", sa.String(length=100), nullable=True),
        sa.Column("active_channel", sa.String(length=16), nullable=True),
        sa.Column("lease_id", sa.String(length=36), nullable=True),
        sa.Column("id", sa.String(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("active_channel"),
    )
    with op.batch_alter_table("sync_jobs", schema=None) as batch_op:
        batch_op.create_index("ix_sync_due", ["channel", "due_at"], unique=False)

    # Existing search documents lack publication and translation revisions.
    # Rebuild once, after the migration commits and an API worker is running.
    op.execute("""
        INSERT INTO sync_jobs (id, channel, payload, created_at, due_at, attempts)
        SELECT 'upgrade-017', 'search', '{"action": "locales"}', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 0
        WHERE EXISTS (SELECT 1 FROM content)
    """)


def downgrade() -> None:
    with op.batch_alter_table("sync_jobs", schema=None) as batch_op:
        batch_op.drop_index("ix_sync_due")

    op.drop_table("sync_jobs")
