"""init_db.py brings SQLite databases to the latest migration, old ones included.

Uses its own SQLite files, so it runs in the PostgreSQL CI job too.
"""

import asyncio
import sqlite3

import pytest
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import command
from app.db.init_db import _alembic_config, _create_legacy_tables, create_tables, init_database

HEAD = "032"


def version(path) -> str:
    with sqlite3.connect(path) as db:
        return db.execute("SELECT version_num FROM alembic_version").fetchone()[0]


def columns(path, table) -> set[str]:
    with sqlite3.connect(path) as db:
        return {row[1] for row in db.execute(f"PRAGMA table_info({table})")}


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "site.db"
    return path, f"sqlite+aiosqlite:///{path}"


def test_new_database_is_created_by_migrations(db):
    path, url = db
    asyncio.run(init_database(url, "admin@example.com", "password123"))
    assert version(path) == HEAD
    # the models and the migrations agree on SQLite too
    command.check(_alembic_config(url))
    # running it again is safe
    asyncio.run(init_database(url, "admin@example.com", "password123"))
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT count(*) FROM users").fetchone()[0] == 1
        assert {row[0] for row in conn.execute("SELECT name FROM content_types")} == {"post", "page"}
        assert conn.execute(
            "SELECT code, is_default, is_active FROM locales"
        ).fetchone() == ("en", 1, 1)


def test_conflicting_snapshots_survive_upgrade_and_current_version_is_last(db):
    path, url = db
    cfg = _alembic_config(url)
    command.upgrade(cfg, "011")
    with sqlite3.connect(path) as conn:
        conn.execute(
            "INSERT INTO content (id, content_type_id, slug, status, version, fields, created_by, updated_by) "
            "VALUES ('p','post','story','draft',2,?, 'u', 'u')",
            ('{"title":"winner"}',),
        )
        conn.executemany(
            "INSERT INTO content_versions "
            "(id, content_id, content_type_id, slug, status, fields, version, change_type, created_at) "
            "VALUES (?, 'p','post','story','draft',?,?,'update','2026-01-02 00:00:00')",
            [("v1", "{}", 1), ("a", '{"title":"winner"}', 2), ("b", '{"title":"other"}', 2)],
        )
    command.upgrade(cfg, "head")
    with sqlite3.connect(path) as conn:
        rows = conn.execute("SELECT id, version FROM content_versions ORDER BY version").fetchall()
        assert rows == [("v1", 1), ("b", 2), ("a", 3)]
        assert conn.execute("SELECT fields, version FROM content WHERE id='p'").fetchone() == (
            '{"title":"winner"}', 3
        )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE content_versions SET version = 2 WHERE id = 'a'")
    command.downgrade(cfg, "011")
    command.upgrade(cfg, "head")
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT count(*) FROM content_versions").fetchone()[0] == 3


def test_database_from_before_migrations_is_stamped_and_upgraded(db):
    path, url = db

    async def old_style():  # what init_db used to do for SQLite
        engine = create_async_engine(url)
        async with engine.begin() as conn:
            await conn.run_sync(_create_legacy_tables)
        await engine.dispose()

    asyncio.run(old_style())
    with sqlite3.connect(path) as conn:  # a site set up before migration 005
        for column in ("manifest", "is_available", "load_error"):
            conn.execute(f"ALTER TABLE plugins DROP COLUMN {column}")
        conn.execute("INSERT INTO roles (id, name, permissions) VALUES ('r1', 'custom', '[]')")

    asyncio.run(create_tables(url))

    assert version(path) == HEAD
    assert {"owner", "cursor", "generation"} <= columns(path, "wordpress_jobs")
    assert {"wp_id", "baseline"} <= columns(path, "wordpress_records")
    assert {"page", "counts"} <= columns(path, "wordpress_batches")
    assert {"accent_color", "theme", "locale"} <= columns(path, "users")
    assert {"manifest", "is_available", "load_error"} <= columns(path, "plugins")
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT name FROM roles WHERE id = 'r1'").fetchone() == ("custom",)


def test_form_inbox_upgrade_keeps_custom_roles_and_grants_only_the_admin(db):
    path, url = db
    config = _alembic_config(url)
    command.upgrade(config, "021")
    with sqlite3.connect(path) as conn:
        conn.executemany(
            "INSERT INTO roles (id, name, permissions) VALUES (?, ?, ?)",
            [("a", "admin", '["users:manage"]'), ("b", "editor", '["content:read"]')],
        )
    command.upgrade(config, "head")
    with sqlite3.connect(path) as conn:
        grants = conn.execute("SELECT permissions FROM roles WHERE id='a'").fetchone()[0]
        assert "forms:manage" in grants and "leads:manage" in grants and "users:manage" in grants
        assert conn.execute("SELECT permissions FROM roles WHERE id='b'").fetchone() == ('["content:read"]',)
    command.downgrade(config, "021")
    assert not columns(path, "forms")
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT permissions FROM roles WHERE id='a'").fetchone() == ('["users:manage"]',)


def test_profile_accent_upgrade_and_downgrade_preserve_existing_accounts(db):
    path, url = db
    cfg = _alembic_config(url)
    command.upgrade(cfg, "019")
    with sqlite3.connect(path) as conn:
        conn.execute("INSERT INTO roles (id, name, permissions) VALUES ('r', 'custom', '[]')")
        conn.execute(
            "INSERT INTO users (id, username, email, password_hash, role_id) "
            "VALUES ('u', 'writer', 'writer@example.com', 'existing', 'r')"
        )
    command.upgrade(cfg, "020")
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT accent_color FROM users WHERE id='u'").fetchone() == (None,)
        conn.execute("UPDATE users SET accent_color='#00ff00' WHERE id='u'")
    command.upgrade(cfg, "021")
    with sqlite3.connect(path) as conn:
        assert conn.execute(
            "SELECT accent_color, theme, locale FROM users WHERE id='u'"
        ).fetchone() == ("#00ff00", None, None)
        conn.execute("UPDATE users SET theme='dark', locale='ru' WHERE id='u'")
    command.downgrade(cfg, "020")
    assert {"theme", "locale"}.isdisjoint(columns(path, "users"))
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT accent_color FROM users WHERE id='u'").fetchone() == ("#00ff00",)
    command.downgrade(cfg, "019")
    assert "accent_color" not in columns(path, "users")
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT password_hash, role_id FROM users WHERE id='u'").fetchone() == (
            "existing", "r"
        )


def test_editorial_policy_opt_in_and_discussion_upgrade(db):
    path, url = db
    config = _alembic_config(url)
    command.upgrade(config, "030")
    with sqlite3.connect(path) as conn:
        conn.execute(
            "INSERT INTO editor_discussions "
            "(id, content_id, locale, source_version, path, block_type, author, body, lock) "
            "VALUES ('d','p','',1,'blocks.0','hero','u','original',1)"
        )
    for _ in range(2):
        command.upgrade(config, HEAD)
        with sqlite3.connect(path) as conn:
            assert conn.execute("SELECT * FROM editorial_policy").fetchall() == [(1, 0, 1)]
            assert conn.execute(
                "SELECT path, body, block_id, block_suffix FROM editor_discussions"
            ).fetchone() == ("blocks.0", "original", None, None)
        command.downgrade(config, "030")
        assert "block_id" not in columns(path, "editor_discussions")


def test_tag_index_backfills_translation_and_rebuilds_after_downgrade(db):
    path, url = db
    config = _alembic_config(url)
    command.upgrade(config, "031")
    with sqlite3.connect(path) as conn:
        conn.execute(
            """INSERT INTO content (id, content_type_id, slug, status, fields, created_by, updated_by)
               VALUES ('p','post','story','published','{"tags":" garden, garden "}', 'u', 'u')"""
        )
        conn.execute(
            """INSERT INTO content_translations (id, content_id, locale_id, status, fields, progress)
               VALUES ('t','p','ru','published','{"tags":["a,b", " сад "]}', 100)"""
        )
    for tag in ("garden", "new"):
        command.upgrade(config, "032")
        with sqlite3.connect(path) as conn:
            assert sorted(conn.execute("SELECT locale_id, tag FROM content_tag_index")) == [
                ("", tag), ("ru", "a,b"), ("ru", "сад")
            ]
        command.downgrade(config, "031")
        assert not columns(path, "content_tag_index")
        with sqlite3.connect(path) as conn:
            conn.execute("""UPDATE content SET fields='{"tags":"new"}'""")
