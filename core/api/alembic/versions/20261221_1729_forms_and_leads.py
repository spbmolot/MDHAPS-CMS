"""forms and leads

Revision ID: 022
Revises: 021
Create Date: 2026-12-21 17:29:14.305136+00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "022"
down_revision: str | None = "021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


JSON = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
NEW_GRANTS = ("forms:manage", "leads:manage")


def _update_admin_grants(grant: bool) -> None:
    # An existing installation keeps all other role choices. Super admins
    # already inherit the new permissions via their wildcard.
    roles = sa.table("roles", sa.column("name", sa.String), sa.column("permissions", JSON))
    db = op.get_bind()
    admin = roles.c.name == "admin"
    old = db.scalar(sa.select(roles.c.permissions).where(admin))
    if not isinstance(old, list):
        return
    permissions = [item for item in old if item not in NEW_GRANTS]
    if grant:
        permissions.extend(NEW_GRANTS)
    db.execute(roles.update().where(admin).values(permissions=permissions))


def upgrade() -> None:
    op.create_table(
        "form_rate_limits",
        sa.Column("bucket", sa.String(length=64), nullable=False),
        sa.Column("minute", sa.Integer(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("bucket"),
    )
    with op.batch_alter_table("form_rate_limits", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_form_rate_limits_minute"), ["minute"], unique=False)

    op.create_table(
        "forms",
        sa.Column("slug", sa.String(length=63), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column(
            "title",
            JSON,
            nullable=False,
        ),
        sa.Column(
            "description",
            JSON,
            nullable=False,
        ),
        sa.Column(
            "submit_label",
            JSON,
            nullable=False,
        ),
        sa.Column(
            "fields",
            JSON,
            nullable=False,
        ),
        sa.Column(
            "channels",
            JSON,
            nullable=False,
        ),
        sa.Column("published", sa.Boolean(), nullable=False),
        sa.Column("views", sa.Integer(), nullable=False),
        sa.Column("id", sa.String(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.create_table(
        "form_challenges",
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.Column("form_id", sa.String(), nullable=False),
        sa.Column("locale", sa.String(length=10), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["form_id"], ["forms.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("digest"),
    )
    with op.batch_alter_table("form_challenges", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_form_challenges_expires_at"), ["expires_at"], unique=False
        )

    op.create_table(
        "form_leads",
        sa.Column("form_id", sa.String(), nullable=False),
        sa.Column("form_slug", sa.String(length=63), nullable=False),
        sa.Column(
            "form_title",
            JSON,
            nullable=False,
        ),
        sa.Column("form_version", sa.Integer(), nullable=False),
        sa.Column(
            "fields",
            JSON,
            nullable=False,
        ),
        sa.Column("locale", sa.String(length=10), nullable=False),
        sa.Column(
            "values",
            JSON,
            nullable=False,
        ),
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column(
            "history",
            JSON,
            nullable=False,
        ),
        sa.Column("id", sa.String(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["form_id"],
            ["forms.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("form_leads", schema=None) as batch_op:
        batch_op.create_index("ix_form_leads_created", ["created_at", "id"], unique=False)
        batch_op.create_index(
            "ix_form_leads_queue", ["form_id", "status", "created_at"], unique=False
        )

    op.create_table(
        "form_deliveries",
        sa.Column("lead_id", sa.String(), nullable=False),
        sa.Column("channel", sa.String(length=16), nullable=False),
        sa.Column("destination", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.String(length=40), nullable=True),
        sa.Column("id", sa.String(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["lead_id"], ["form_leads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lead_id", "channel", name="uq_form_deliveries_lead_channel"),
    )
    with op.batch_alter_table("form_deliveries", schema=None) as batch_op:
        batch_op.create_index("ix_form_deliveries_due", ["status", "next_attempt_at"], unique=False)

    op.create_table(
        "form_files",
        sa.Column("lead_id", sa.String(), nullable=False),
        sa.Column("key", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("id", sa.String(), nullable=False),
        sa.ForeignKeyConstraint(["lead_id"], ["form_leads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("form_files", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_form_files_lead_id"), ["lead_id"], unique=False)

    _update_admin_grants(True)


def downgrade() -> None:
    _update_admin_grants(False)
    with op.batch_alter_table("form_files", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_form_files_lead_id"))

    op.drop_table("form_files")
    with op.batch_alter_table("form_deliveries", schema=None) as batch_op:
        batch_op.drop_index("ix_form_deliveries_due")

    op.drop_table("form_deliveries")
    with op.batch_alter_table("form_leads", schema=None) as batch_op:
        batch_op.drop_index("ix_form_leads_queue")
        batch_op.drop_index("ix_form_leads_created")

    op.drop_table("form_leads")
    with op.batch_alter_table("form_challenges", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_form_challenges_expires_at"))

    op.drop_table("form_challenges")
    op.drop_table("forms")
    with op.batch_alter_table("form_rate_limits", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_form_rate_limits_minute"))

    op.drop_table("form_rate_limits")
