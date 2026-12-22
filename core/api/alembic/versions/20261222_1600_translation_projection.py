"""Exclude visual block styles from translation freshness in PostgreSQL."""

from alembic import op
from app.db import translation_ddl_v1

revision = "027"
down_revision = "026"
branch_labels = None
depends_on = None


def upgrade() -> None:
    translation_ddl_v1.install(op.get_bind())


def downgrade() -> None:
    translation_ddl_v1.uninstall(op.get_bind())
