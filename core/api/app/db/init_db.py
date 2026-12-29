"""Database initialization script"""

import asyncio
import sys
from pathlib import Path
from uuid import uuid4

from sqlalchemy import inspect, select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

API_DIR = Path(__file__).resolve().parents[2]
# Allow direct invocation from the installer before importing application modules.
if __package__ in (None, ""):
    sys.path.insert(0, str(API_DIR))

from app.db.base import Base  # noqa: E402
from app.db.core_models import Role, User  # noqa: E402
from app.db.models import content_version, translation  # noqa: E402,F401
from app.security.auth import hash_password  # noqa: E402
from app.security.permissions import FLEET_CLIENT, SYSTEM_ROLES, role_permissions  # noqa: E402


def _alembic_config(database_url: str):
    from alembic.config import Config

    config = Config(str(API_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(API_DIR / "alembic"))
    config.attributes["database_url"] = database_url
    return config


def run_migrations(database_url: str, stamp: str | None = None) -> None:
    """alembic upgrade head, after marking an unversioned database with `stamp`."""
    from alembic import command

    config = _alembic_config(database_url)
    if stamp:
        command.stamp(config, stamp)
    command.upgrade(config, "head")


def _legacy_revision(sync_conn) -> str | None:
    """Revision matching a database made by create_all before migrations were
    used everywhere (it has tables but no alembic_version); None otherwise."""
    inspector = inspect(sync_conn)
    tables = set(inspector.get_table_names())
    if "alembic_version" in tables or "users" not in tables:
        return None
    # create_all made every model table; only the columns of 005 may be missing
    plugin_columns = {c["name"] for c in inspector.get_columns("plugins")}
    return "005" if "manifest" in plugin_columns else "004"


def _create_legacy_tables(sync_conn) -> None:
    """Fill gaps in a pre-migration database without pre-creating objects whose
    creation is the job of migrations after the stamp (api_keys, content_types,
    and the scheduling columns of 008)."""
    original_tables = set(inspect(sync_conn).get_table_names())
    tables = [
        table for table in Base.metadata.sorted_tables
        if table.name not in {
            "api_keys", "content_types", "audit_log", "comments", "sync_jobs", "catalog_changes",
            "editorial_revisions", "editorial_policy", "page_sections", "forms", "form_leads",
            "form_files", "form_deliveries", "form_challenges", "form_rate_limits", "weekly_reports",
            "media_groups", "media_collection_items", "media_fingerprints",
            "editor_discussions", "editor_replies", "content_sandboxes", "sandbox_entries", "imported_sources",
            "wordpress_jobs", "wordpress_records", "wordpress_batches", "content_tag_index",
        }
    ]
    Base.metadata.create_all(sync_conn, tables=tables)

    # When the legacy database is complete create_all above changes nothing. In
    # a partial database (and in the regression test, which builds one from an
    # empty file) the current model would otherwise add columns that did not
    # exist at revision 004/005; migration 008 must still be able to add them.
    # Never drop them from a pre-existing content table: such a database is not
    # a normal pre-migration site, and failing loudly is safer than data loss.
    if "users" not in original_tables:
        # Leave the preference columns to migrations 020 and 021, only on a newly built table.
        for column in ("accent_color", "theme", "locale"):
            sync_conn.execute(text(f"ALTER TABLE users DROP COLUMN {column}"))
    if "content" not in original_tables:
        columns = {c["name"] for c in inspect(sync_conn).get_columns("content")}
        for index_name in ("ix_content_publish_at", "ix_content_unpublish_at"):
            sync_conn.execute(text(f"DROP INDEX IF EXISTS {index_name}"))
        for column in ("publish_at", "unpublish_at"):
            if column in columns:
                sync_conn.execute(text(f"ALTER TABLE content DROP COLUMN {column}"))


async def create_tables(database_url: str) -> None:
    """Bring the schema to the latest version with Alembic (PostgreSQL and SQLite).

    Databases created earlier from the models (no alembic_version table) get
    the tables they miss, are stamped with the matching revision and upgraded,
    so later migrations apply to them too.
    """
    engine = create_async_engine(database_url)
    async with engine.begin() as conn:
        stamp = await conn.run_sync(_legacy_revision)
        if stamp:
            await conn.run_sync(_create_legacy_tables)
            stamp = await conn.run_sync(_legacy_revision)
    await engine.dispose()

    if stamp:
        print(f"  Existing database without migration history: marked as revision {stamp}")
    # env.py runs its own event loop, so keep it off this one
    await asyncio.to_thread(run_migrations, database_url, stamp)
    print("✓ Database migrated to the latest version")


async def create_default_roles(session: AsyncSession) -> dict[str, str]:
    """Create default roles and return their IDs"""
    descriptions = {
        "super_admin": "Full system access",
        "admin": "Content and user management",
        "editor": "Content creation and publishing",
        "contributor": "Own drafts and media, translations",
        "viewer": "Read-only access to media, schemas and history",
    }
    role_ids = {}
    for name, permissions in SYSTEM_ROLES.items():
        # The agency panel installs the restricted role with its first client.
        if name == FLEET_CLIENT:
            continue
        # Check if role exists
        result = await session.execute(
            text("SELECT id FROM roles WHERE name = :name"),
            {"name": name},
        )
        existing = result.scalar_one_or_none()

        if existing:
            role_ids[name] = existing
            print(f"  Role '{name}' already exists")
        else:
            role = Role(
                id=str(uuid4()),
                name=name,
                description=descriptions[name],
                permissions=permissions,
            )
            session.add(role)
            role_ids[name] = role.id
            print(f"  ✓ Created role '{name}'")

    await session.commit()
    return role_ids


async def create_admin_user(
    session: AsyncSession,
    email: str,
    password: str,
    role_id: str,
) -> str:
    """Create admin user and return user ID"""
    # Check if user exists
    result = await session.execute(
        text("SELECT id FROM users WHERE email = :email"),
        {"email": email},
    )
    existing = result.scalar_one_or_none()

    if existing:
        print(f"  User '{email}' already exists")
        return existing

    user_id = str(uuid4())
    user = User(
        id=user_id,
        email=email,
        username=email.split("@")[0],
        password_hash=hash_password(password),
        first_name="Admin",
        last_name="User",
        is_active=True,
        email_verified=True,
        role_id=role_id,
    )
    session.add(user)
    await session.commit()

    print(f"  ✓ Created admin user '{email}'")
    return user_id


async def init_database(
    database_url: str,
    admin_email: str | None = None,
    admin_password: str | None = None,
) -> None:
    """Initialize database with tables, roles, and admin user"""
    print("\n=== MDHAPS Database Initialization ===\n")

    # Create tables
    await create_tables(database_url)

    # Create engine and session
    engine = create_async_engine(database_url)

    from sqlalchemy.ext.asyncio import async_sessionmaker

    async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        # Create roles
        print("\nCreating roles...")
        role_ids = await create_default_roles(session)
        for role in await session.scalars(select(Role).order_by(Role.name)):
            grants = role_permissions(role.name, role.permissions)
            if "translations:write" in grants:
                ability = "edit and publish" if "translations:publish" in grants else "edit drafts only"
                print(f"  Translations — {role.name}: {ability}")

        if admin_email and admin_password:
            print("\nCreating admin user...")
            await create_admin_user(
                session,
                email=admin_email,
                password=admin_password,
                role_id=role_ids["super_admin"],
            )

    await engine.dispose()

    print("\n=== Database initialization complete ===\n")


def get_database_url() -> str:
    """DATABASE_URL from the environment or core/api/.env, as the API itself uses it."""
    from app.config import Settings

    return Settings(_env_file=API_DIR / ".env").database_url


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Create or upgrade the MDHAPS database: schema, roles and, "
        "if --admin-email is given, a super admin. Safe to run again."
    )
    parser.add_argument("--database-url", help="Database URL (default: DATABASE_URL from core/api/.env)")
    parser.add_argument("--admin-email", help="Create this super admin if missing")
    parser.add_argument("--admin-password", help="Password for --admin-email")

    args = parser.parse_args()
    if bool(args.admin_email) != bool(args.admin_password):
        parser.error("--admin-email and --admin-password go together")

    asyncio.run(init_database(args.database_url or get_database_url(), args.admin_email, args.admin_password))
