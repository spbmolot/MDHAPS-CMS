"""Index exact source and translated tags, including pre-existing content."""
import sqlalchemy as sa

from alembic import op
from app.db import tag_ddl_v1

revision = "032"
down_revision = "031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_content_post_order",
        "content",
        ["content_type_id", "status", sa.text("published_at DESC"), sa.text("created_at DESC"), "id"],
        if_not_exists=True,
    )
    op.create_table(
        "content_tag_index",
        sa.Column("content_id", sa.String(), nullable=False),
        sa.Column("locale_id", sa.String(), nullable=False),
        sa.Column("prefix", sa.String(128), nullable=False),
        sa.Column("tag", sa.Text(), nullable=False),
    )
    tag_ddl_v1.install(op.get_bind(), backfill=True)
    op.create_index("ix_tag_lookup", "content_tag_index", ["prefix", "locale_id", "content_id"])
    op.create_index("ix_tag_owner", "content_tag_index", ["content_id", "locale_id"])


def downgrade() -> None:
    tag_ddl_v1.uninstall(op.get_bind())
    op.drop_table("content_tag_index")
    op.drop_index("ix_content_post_order", table_name="content")
