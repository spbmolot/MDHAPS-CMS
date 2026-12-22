"""Seed the default English locale on fresh installations

Revision ID: 011
Revises: 010
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "011"
down_revision: str | None = "010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SEED_LOCALE_ID = "00000000-0000-0000-0000-000000000001"


def upgrade() -> None:
    """Fresh sites need one active default locale for content rendering/search.

    The row is inserted only when the table is empty: existing installations may
    deliberately use another default language and must not be overwritten.
    """
    connection = op.get_bind()
    has_locale = connection.execute(sa.text("SELECT 1 FROM locales LIMIT 1")).first()
    if has_locale:
        return

    locales = sa.table(
        "locales",
        sa.column("id", sa.String),
        sa.column("code", sa.String),
        sa.column("name", sa.String),
        sa.column("native_name", sa.String),
        sa.column("is_default", sa.Boolean),
        sa.column("is_active", sa.Boolean),
        sa.column("direction", sa.String),
    )
    connection.execute(
        locales.insert().values(
            id=SEED_LOCALE_ID,
            code="en",
            name="English",
            native_name="English",
            is_default=True,
            is_active=True,
            direction="ltr",
        )
    )


def downgrade() -> None:
    # Remove only the exact seed row and only while no translations depend on it;
    # a downgrade must not cascade-delete user data created after the upgrade.
    connection = op.get_bind()
    connection.execute(
        sa.text(
            "DELETE FROM locales "
            "WHERE id = :locale_id "
            "AND NOT EXISTS (SELECT 1 FROM content_translations WHERE locale_id = :locale_id)"
        ),
        {"locale_id": SEED_LOCALE_ID},
    )
