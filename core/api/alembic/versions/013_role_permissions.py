"""Seed effective permissions for pre-RBAC system roles.

Revision ID: 013
Revises: 012

IDs, descriptions, custom grants and role memberships remain untouched.
Missing built-in roles are created by init_db as on a fresh installation.
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "013"
down_revision = "012"
branch_labels = None
depends_on = None


# Fixed snapshot. Future permission changes require their own migration.
PERMISSIONS = (
    "dashboard:read",
    "content:read",
    "content:write:own",
    "content:write",
    "content:publish",
    "content:delete",
    "content:preview",
    "versions:read",
    "translations:read",
    "translations:write",
    "translations:delete",
    "content_types:read",
    "content_types:manage",
    "media:read",
    "media:write:own",
    "media:write",
    "search:read",
    "search:stats",
    "analytics:read",
    "users:manage",
    "roles:manage",
    "settings:manage",
    "themes:manage",
    "locales:manage",
    "plugins:use",
    "plugins:manage",
    "api_keys:manage",
    "webhooks:manage",
    "audit:read",
    "cache:revalidate",
    "comments:moderate",
)

_VIEWER = ["content_types:read", "versions:read", "translations:read", "media:read", "search:stats"]
_CONTRIBUTOR = [*_VIEWER, "content:read", "content:write:own", "media:write:own", "translations:write"]
SYSTEM_ROLES = {
    "super_admin": ["*"],
    "admin": list(PERMISSIONS),
    "editor": [
        *_CONTRIBUTOR,
        "content:write",
        "content:publish",
        "content:delete",
        "content:preview",
        "media:write",
        "search:read",
        "analytics:read",
        "plugins:use",
        "cache:revalidate",
        "comments:moderate",
    ],
    "contributor": _CONTRIBUTOR,
    "viewer": _VIEWER,
}


_OLD_GRANTS = {
    "super_admin": ["*"],
    "admin": ["content:*", "media:*", "user:read", "user:create", "user:update"],
    "editor": ["content:create", "content:read", "content:update", "content:publish", "media:*"],
    "contributor": [
        "content:create", "content:read", "content:update:own", "media:create", "media:read",
    ],
    "viewer": [],
}


def _set_grants(roles: dict[str, list[str]]) -> None:
    table = sa.table(
        "roles",
        sa.column("name", sa.String(100)),
        sa.column("permissions", sa.JSON().with_variant(JSONB(), "postgresql")),
    )
    for name, permissions in roles.items():
        op.execute(table.update().where(table.c.name == name).values(permissions=permissions))


def upgrade() -> None:
    _set_grants(SYSTEM_ROLES)


def downgrade() -> None:
    _set_grants(_OLD_GRANTS)
