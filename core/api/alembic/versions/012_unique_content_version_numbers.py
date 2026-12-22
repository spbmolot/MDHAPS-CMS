"""unique content version numbers

Revision ID: 012
Revises: 011
Create Date: 2026-12-16 20:52:11.772707+00:00

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "012"
down_revision: str = "011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None
INDEX = "uq_content_versions_content_version"


def _repair_history(connection, content_id: str) -> None:
    """Preserve every snapshot and move colliding numbers forward, keeping gaps."""
    current = connection.execute(
        sa.text("SELECT version, slug, status, fields, meta FROM content WHERE id = :id"),
        {"id": content_id},
    ).first()
    rows = connection.execute(
        sa.text(
            "SELECT id, version, slug, status, fields, meta FROM content_versions "
            "WHERE content_id = :id ORDER BY version, created_at, id"
        ),
        {"id": content_id},
    ).all()
    # If writers raced on the last version, keep the actual live state last
    # even when timestamps tie. Never overwrite the live fields from history.
    if current:
        rows.sort(key=lambda row: (row.version, row[1:] == tuple(current)))
    last = 0
    for row in rows:
        last = max(last + 1, row.version)
        if last != row.version:
            connection.execute(
                sa.text("UPDATE content_versions SET version = :n WHERE id = :id"),
                {"n": last, "id": row.id},
            )
    if current and last > current.version:
        connection.execute(
            sa.text("UPDATE content SET version = :n WHERE id = :id"),
            {"n": last, "id": content_id},
        )


def upgrade() -> None:
    connection = op.get_bind()
    # Legacy installs may have created this table from today's ORM metadata.
    if any(i["name"] == INDEX and i["unique"] for i in sa.inspect(connection).get_indexes("content_versions")):
        return
    affected = connection.scalars(
        sa.text(
            "SELECT DISTINCT content_id FROM content_versions "
            "GROUP BY content_id, version HAVING count(*) > 1"
        )
    ).all()
    for content_id in affected:
        _repair_history(connection, content_id)
    op.create_index(INDEX, "content_versions", ["content_id", "version"], unique=True)


def downgrade() -> None:
    # Restoring duplicate version numbers would make the history unreadable.
    op.drop_index(INDEX, table_name="content_versions")
