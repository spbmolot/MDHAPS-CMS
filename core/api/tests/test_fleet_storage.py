"""An update is valid only for the verified backup and the unchanged installation."""

import json
import os
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from app.services import fleet_ops as ops
from app.services import fleet_storage as storage


def _site(tmp_path, name="alpha", postgres=None):
    site = {"id": name, "name": name, "template": "default"}
    path = tmp_path / "sites" / name
    for folder in ("core/api/app/db", "data", "config", "backups", "content/uploads", "plugins"):
        (path / folder).mkdir(exist_ok=True, parents=True)
    ports = {"api": 23456, "admin": 23457, "theme": 23458, "plugins": 23459}
    env = ops._site_env(path, ports)
    if postgres:
        env = env.replace("sqlite+aiosqlite:///../../data/site.db", postgres)
    else:
        with closing(sqlite3.connect(path / "data/site.db")) as db:
            db.executescript(
                """
                CREATE TABLE alembic_version(version_num TEXT);
                INSERT INTO alembic_version VALUES ('030');
                CREATE TABLE form_leads(id TEXT PRIMARY KEY, version INTEGER, updated_at TEXT);
                INSERT INTO form_leads VALUES ('first', 1, 'yesterday');
            """
            )
    ops._write(path / "core/api/.env", env)
    managed = {
        "package.json": {"version": "1.4.0"},
        "themes/default/theme.json": {"version": "1"},
        "themes/default/package.json": {"name": "default"},
        "core/api/app/db/init_db.py": "",
        "plugins/reading-time/plugin.json": {"version": "1"},
        "plugins/seo/plugin.json": {"version": "1"},
    }
    for name, content in managed.items():
        (path / name).parent.mkdir(parents=True, exist_ok=True)
        ops._write(path / name, content)
    ops._write(
        path / "instance.json",
        {**site, "ports": ports, "managed": list(managed), "restart_required": False},
    )
    target = tmp_path / "next.json"
    ops._write(target, {"version": "1.5.0"})
    release = {
        "package.json": target,
        "themes/default/package.json": path / "themes/default/package.json",
        "core/api/app/db/init_db.py": path / "core/api/app/db/init_db.py",
    }
    return site, path, release


def test_reject_extensions_against_the_site_before_installation(tmp_path, monkeypatch):
    from app.services import fleet

    site, path, _ = _site(tmp_path)
    theme = tmp_path / "theme.json"
    plugin = tmp_path / "plugin.json"
    ops._write(theme, {"version": "1.0.0", "requires": {"cms": "^1.8.0"}})
    ops._write(plugin, {"version": "1.0.0", "slug": "seo", "requires": {"cms": "^1.8.0"}})
    release = {
        "package.json": path / "package.json",
        "themes/default/theme.json": theme,
        "plugins/seo/plugin.json": plugin,
        "plugins/reading-time/plugin.json": path / "plugins/reading-time/plugin.json",
    }
    monkeypatch.setattr(ops, "_release", lambda component, template: release)
    monkeypatch.setattr(ops, "_backup", lambda *_: pytest.fail("backup started"))
    monkeypatch.setattr(ops, "_run", lambda *_: pytest.fail("seeding started"))
    for action in ("update_theme", "update_plugins", "create"):
        target = site if action != "create" else {**site, "id": "new-site"}
        with pytest.raises(ops.FleetError, match="extension_incompatible") as exc:
            ops.execute(tmp_path, target, action)
        assert fleet.failure(exc.value) == "extension_incompatible"
    assert not (tmp_path / "sites/new-site").exists()
    assert not (tmp_path / "private/new-site.json").exists()
    for key in ("themes/default/theme.json", "plugins/seo/plugin.json"):
        assert ops._read(path / key) == {"version": "1"}


def test_prepared_archive_bound_to_site_version_and_submissions(tmp_path, monkeypatch):
    monkeypatch.setattr(ops, "_health", lambda _: ("ready", "1.4.0"))
    site, path, files = _site(tmp_path)
    proof = ops.prepare(tmp_path, site)
    assert ops.database(tmp_path, "alpha") == proof.database == "sqlite"
    original = proof.archive.read_bytes()
    proof.archive.write_bytes(original[:-1])
    with pytest.raises(ops.FleetError, match="backup_invalid"):
        ops.execute(tmp_path, site, "update_cms", prepared=proof, release=files)
    proof.archive.write_bytes(original)
    other, _, _ = _site(tmp_path, "beta")
    with pytest.raises(ops.FleetError, match="site_changed"):
        ops.verify(tmp_path, other, proof)
    initial = (path / "package.json").read_bytes()
    ops._write(path / "package.json", {"version": "other"})
    with pytest.raises(ops.FleetError, match="site_changed"):
        ops.verify(tmp_path, site, proof)
    (path / "package.json").write_bytes(initial)
    with closing(sqlite3.connect(path / "data/site.db")) as db, db:
        db.execute("INSERT INTO form_leads VALUES ('new', 1, 'today')")
    with pytest.raises(ops.FleetError, match="submissions_changed"):
        ops.execute(tmp_path, site, "update_cms", prepared=proof, release=files)
    assert (path / "package.json").read_bytes() == initial
    assert len(ops.backups(tmp_path, "alpha")) == 1
    renewed = ops.prepare(tmp_path, site)
    result = ops.execute(tmp_path, site, "update_cms", prepared=renewed, release=files)
    assert result["backup_count"] == 2
    assert result["cms_version"] == "1.5.0" and result["runtime_version"] == "1.4.0"
    assert result["restart_required"]
    with closing(sqlite3.connect(path / "data/site.db")) as db:
        assert db.execute("SELECT COUNT(*) FROM form_leads").fetchone() == (2,)


def test_submission_during_staging_stops_file_switch(tmp_path, monkeypatch):
    site, path, files = _site(tmp_path)
    proof = ops.prepare(tmp_path, site)
    copy = shutil.copyfile

    def add_submission(source, destination, **kwargs):
        if Path(source) == files["package.json"]:
            with closing(sqlite3.connect(path / "data/site.db")) as db, db:
                db.execute("UPDATE form_leads SET id = 'replacement'")
        return copy(source, destination, **kwargs)

    monkeypatch.setattr(shutil, "copyfile", add_submission)
    with pytest.raises(ops.FleetError, match="submissions_changed"):
        ops.execute(tmp_path, site, "update_cms", prepared=proof, release=files)
    assert ops._read(path / "package.json")["version"] == "1.4.0"
    with closing(sqlite3.connect(path / "data/site.db")) as db:
        assert db.execute("SELECT id FROM form_leads").fetchone() == ("replacement",)


def test_sqlite_writer_excluded_for_switch(tmp_path):
    _, path, _ = _site(tmp_path)
    settings = storage.inspect(path)

    def writer(_release):
        with closing(sqlite3.connect(path / "data/site.db", timeout=0.01)) as db, db:
            with pytest.raises(sqlite3.OperationalError, match="locked"):
                db.execute("INSERT INTO form_leads VALUES ('during', 1, 'today')")

    storage.submissions(settings, apply=writer)


def test_postgres_and_sqlite_sibling_isolation(tmp_path, monkeypatch):
    monkeypatch.setattr(ops.shutil, "which", lambda tool: tool)
    dsn = "postgresql+asyncpg://user:some_password@localhost:5432/one"
    _, a, _ = _site(tmp_path, postgres=dsn)
    _, b, _ = _site(tmp_path, "beta", dsn.replace("localhost", "127.0.0.1"))
    assert ops.database(tmp_path, "alpha") == "unknown"
    env = (b / "core/api/.env").read_text("utf8")
    ops._write(b / "core/api/.env", env.replace("/one", "/two"))
    assert ops.database(tmp_path, "alpha") == ops.database(tmp_path, "beta") == "postgresql"
    assert "some_password" not in repr(storage.inspect(a))
    ops._write(b / "core/api/.env", env.replace("/one", "/two") + "\nuploads_dir=../alpha")
    assert ops.database(tmp_path, "beta") == "unknown"
    ops._write(b / "core/api/.env", (a / "core/api/.env").read_text("utf8").replace("/one", "/two"))
    assert ops.database(tmp_path, "alpha") == "unknown"


@pytest.mark.parametrize(
    "dsn",
    [
        "postgresql+asyncpg://u:p@localhost/x?host=other",
        "postgresql+asyncpg://u:p@localhost/x?service=other",
        "postgresql+asyncpg://u:p@localhost/x?passfile=sibling",
        "sqlite+aiosqlite:///../../../beta/data/site.db",
        "sqlite+aiosqlite:///../../data/site.db?uri=true",
    ],
)
def test_reject_storage_override(tmp_path, dsn):
    site, _, _ = _site(tmp_path, postgres=dsn)
    assert ops.database(tmp_path, "alpha") == "unknown"
    with pytest.raises(ops.FleetError, match="invalid_site"):
        ops.prepare(tmp_path, site)


@pytest.mark.skipif(
    not os.environ.get("MDHAPS_TEST_DATABASE_URL", "").startswith("postgresql+asyncpg://")
    or not all(shutil.which(tool) for tool in ("pg_restore", "pg_dump")),
    reason="Needs the disposable PostgreSQL test database and PostgreSQL tools",
)
def test_postgres_backup_and_code_update(api, tmp_path, monkeypatch):
    monkeypatch.setattr(ops, "_health", lambda _: "offline")
    site, path, files = _site(tmp_path, postgres=os.environ["MDHAPS_TEST_DATABASE_URL"])
    proof = ops.prepare(tmp_path, site)
    assert proof.database == "postgresql"
    migration = tmp_path / "new.py"
    migration.write_text("# migration", "utf8")
    with pytest.raises(ops.FleetError, match="postgres_migration_required"):
        ops.execute(
            tmp_path,
            site,
            "update_cms",
            prepared=proof,
            release={**files, "core/api/alembic/versions/new.py": migration},
        )
    assert ops._read(path / "package.json")["version"] == "1.4.0"
    result = ops.execute(tmp_path, site, "update_cms", prepared=proof, release=files)
    assert result["database"] == "postgresql"
    assert result["backup_count"] == 1
    assert result["cms_version"] == "1.5.0"
    assert not (path / "data/site.db").exists()
    assert os.environ["MDHAPS_TEST_DATABASE_URL"] not in json.dumps(result)


@pytest.mark.parametrize("value, expected", [("1.5.0", "1.5.0"), ("untrusted address", None)])
def test_ready_api_reports_a_version_only(monkeypatch, value, expected):
    import httpx

    def version(self, url):
        return httpx.Response(200, json={"status": "ready", "version": value})

    monkeypatch.setattr(httpx.Client, "get", version)
    assert ops._health(dict.fromkeys(ops.SERVICES, 23456)) == ("ready", expected)


def test_schema_switch_preserves_writes_during_migration(tmp_path, monkeypatch):
    site, path, files = _site(tmp_path)
    proof = ops.prepare(tmp_path, site)
    migration = tmp_path / "upgrade.py"
    migration.write_text("# migration", "utf8")
    files["core/api/alembic/versions/upgrade.py"] = migration
    old_info = (path / "instance.json").read_bytes()

    def migrated(source, stage, ports):
        database = source / "data/site.db"
        version = storage.digest(database)
        (stage / "data").mkdir()
        shutil.copyfile(database, stage / "data/site.db")
        with closing(sqlite3.connect(database)) as db, db:
            db.executescript(
                "CREATE TABLE editorial(id INTEGER); INSERT INTO editorial VALUES (1);"
            )
        return version

    monkeypatch.setattr(ops, "_migrate", migrated)
    monkeypatch.setattr(ops, "_offline", lambda *_: None)
    with pytest.raises(ops.FleetError, match="site_changed"):
        ops.execute(tmp_path, site, "update_cms", prepared=proof, release=files)
    assert (path / "instance.json").read_bytes() == old_info
    assert ops._read(path / "package.json")["version"] == "1.4.0"
    assert not (path / "core/api/alembic/versions/upgrade.py").exists()
    with closing(sqlite3.connect(path / "data/site.db")) as db:
        assert db.execute("SELECT id FROM editorial").fetchone() == (1,)
