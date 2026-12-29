"""Compare translatable content by block identity without rewriting existing rows."""

from alembic import op
from app.db import translation_ddl_v1, translation_ddl_v2

revision = "029"
down_revision = "028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    translation_ddl_v2.install(op.get_bind())


def downgrade() -> None:
    connection = op.get_bind()
    translation_ddl_v1.install(connection)  # type: ignore[no-untyped-call]  # frozen migration 027
    translation_ddl_v2.uninstall_helpers(connection)
