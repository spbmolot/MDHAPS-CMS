"""Store responsive variants and the editor's focal point.

Revision ID: 014
Revises: 013
Create Date: 2026-12-16 22:06:57.393723+00:00
"""
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "014"
down_revision = "013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # init_db fills missing tables in pre-Alembic installations with the
    # current models. In that case media already has the columns and index.
    inspector = sa.inspect(op.get_bind())
    columns = {col["name"] for col in inspector.get_columns("media")}
    indexes = {idx["name"] for idx in inspector.get_indexes("media")}
    json_type = sa.JSON().with_variant(JSONB(), "postgresql")
    with op.batch_alter_table("media") as batch_op:
        if "focal_point" not in columns:
            batch_op.add_column(sa.Column("focal_point", json_type, nullable=True))
        if "variants" not in columns:
            batch_op.add_column(
                sa.Column("variants", json_type, server_default=sa.text("'[]'"), nullable=False)
            )
        if "ix_media_url" not in indexes:
            batch_op.create_index("ix_media_url", ["url"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("media") as batch_op:
        batch_op.drop_index("ix_media_url")
        batch_op.drop_column("variants")
        batch_op.drop_column("focal_point")
