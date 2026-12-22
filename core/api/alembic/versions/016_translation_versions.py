"""Independent revisions for optimistic locking of translations.

Revision ID: 016
Revises: 015
Create Date: 2026-12-18 13:20:47.548098+00:00

"""
import sqlalchemy as sa

from alembic import op

revision = "016"
down_revision = "015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # init_db creates missing tables of pre-Alembic databases from today's models.
    columns = sa.inspect(op.get_bind()).get_columns("content_translations")
    if not any(column["name"] == "version" for column in columns):
        with op.batch_alter_table("content_translations") as batch_op:
            batch_op.add_column(
                sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False)
            )


def downgrade() -> None:
    with op.batch_alter_table("content_translations") as batch_op:
        batch_op.drop_column("version")
