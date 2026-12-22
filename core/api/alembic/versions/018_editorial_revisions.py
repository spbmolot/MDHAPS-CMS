"""editorial revisions

Revision ID: 018
Revises: 017
Create Date: 2026-12-18 14:00:58.062603+00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "018"
down_revision: Union[str, None] = "017"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _roles(upgrade: bool) -> None:
    table = sa.table(
        "roles",
        sa.column("id", sa.String()),
        sa.column("permissions", sa.JSON().with_variant(postgresql.JSONB(), "postgresql")),
    )
    conn = op.get_bind()
    for key, grants in conn.execute(sa.select(table)).all():
        if not isinstance(grants, list):
            continue
        permission = "translations:publish"
        if upgrade:
            if (
                "translations:write" not in grants
                or "content:publish" not in grants
                or permission in grants
            ):
                continue
            grants = grants + [permission]
        else:
            grants = [p for p in grants if p != permission]
        conn.execute(table.update().where(table.c.id == key).values(permissions=grants))


def upgrade() -> None:
    op.create_table(
        "editorial_revisions",
        sa.Column("content_id", sa.String(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("base_version", sa.Integer(), nullable=False),
        sa.Column("lock", sa.Integer(), nullable=False),
        sa.Column("state", sa.String(length=24), nullable=False),
        sa.Column(
            "data",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=False,
        ),
        sa.Column("author", sa.String(), nullable=False),
        sa.Column("assignee", sa.String(), nullable=True),
        sa.Column("reviewer", sa.String(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("scheduled_by", sa.String(), nullable=True),
        sa.Column("publish_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_version", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["content_id"], ["content.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("editorial_revisions", schema=None) as batch_op:
        batch_op.create_index("ix_editorial_due", ["state", "publish_at"], unique=False)
        batch_op.create_index("uq_editorial_number", ["content_id", "number"], unique=True)

    if not any(
        c["name"] == "source_version"
        for c in sa.inspect(op.get_bind()).get_columns("content_translations")
    ):
        with op.batch_alter_table("content_translations") as batch_op:
            batch_op.add_column(sa.Column("source_version", sa.Integer(), nullable=True))
    _roles(True)


def downgrade() -> None:
    _roles(False)
    with op.batch_alter_table("content_translations", schema=None) as batch_op:
        batch_op.drop_column("source_version")

    with op.batch_alter_table("editorial_revisions", schema=None) as batch_op:
        batch_op.drop_index("uq_editorial_number")
        batch_op.drop_index("ix_editorial_due")

    op.drop_table("editorial_revisions")
