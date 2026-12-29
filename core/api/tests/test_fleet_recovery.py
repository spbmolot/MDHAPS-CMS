"""A Fleet drill must operate only on a clean, throwaway installation."""

import asyncio
import hashlib
import io
import json
import secrets
import sqlite3
import tarfile
from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest

from app.config import get_settings
from app.db.init_db import init_database
from app.services import fleet_recovery as recovery
from scripts import backup


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.delenv("FLEET_RECOVERY_RUNNER", raising=False)
    monkeypatch.setattr(backup, "API_DIR", tmp_path)
    monkeypatch.setattr(backup, "REPO_ROOT", tmp_path)
    db = tmp_path / "source.db"
    db_url = "sqlite+aiosqlite:///" + db.as_posix()
    settings = get_settings().model_copy(
        update={
            "database_url": db_url,
            "uploads_dir": tmp_path / "uploads",
            "config_dir": tmp_path / "config",
            "backups_dir": tmp_path / "backups",
        }
    )
    for directory in (settings.uploads_dir, settings.config_dir, settings.backups_dir):
        directory.mkdir()
    (tmp_path / ".env").write_text(
        "SEARCH_ENABLED=false\nDATABASE_URL="
        + db_url
        + "\nSECRET_KEY="
        + secrets.token_hex(32)
        + "\nJWT_SECRET_KEY="
        + secrets.token_hex(32),
        encoding="utf8",
    )
    asyncio.run(init_database(db_url, "admin@example.org", secrets.token_hex(20)))
    (settings.config_dir / "site-settings.json").write_text('{"siteName":"Trial"}', encoding="utf8")
    media = settings.uploads_dir / "file.txt"
    media.write_bytes(b"sample")
    with closing(sqlite3.connect(db)) as connection, connection:
        user = connection.execute("SELECT id FROM users").fetchone()[0]
        connection.execute(
            "INSERT INTO content (id,content_type_id,slug,created_by,updated_by) "
            "VALUES('doc','post','restored',?,?)",
            (user, user),
        )
        connection.execute(
            "INSERT INTO imported_sources(source_key,fingerprint,content_id,created_at) "
            "VALUES(?,?,'doc',CURRENT_TIMESTAMP)",
            ("a" * 64, "b" * 64),
        )
        connection.execute(
            "INSERT INTO media(id,filename,mime_type,size,storage_path,url,uploaded_by) "
            "VALUES('media','file.txt','text/plain',6,?,'/uploads/file.txt',?)",
            (str(media), user),
        )
        connection.execute(
            "INSERT INTO media_fingerprints(media_id,digest) VALUES('media',?)",
            (hashlib.sha256(media.read_bytes()).hexdigest(),),
        )
    return db, settings


def test_private_recovery_probes_and_corrupt_upload_fail_closed(source):
    db, settings = source
    before = hashlib.sha256(db.read_bytes()).digest()
    archive = backup.create_backup(settings, settings.backups_dir)
    result = recovery.verify(
        archive, expected_sha256=hashlib.sha256(archive.read_bytes()).hexdigest()
    )
    assert result["mode"] == "isolated"
    assert result["duration_ms"] > 0 and result["rpo_seconds"] >= 0
    assert result["checks"] == list(recovery.CHECKS)
    assert hashlib.sha256(db.read_bytes()).digest() == before
    assert str(db) not in json.dumps(result)
    # Same byte count, wrong contents. Archive format and tar checksum still pass.
    # Simulate corruption after creation, since the backup writer also verifies originals.
    different = settings.backups_dir / "altered.tar.gz"
    with tarfile.open(archive) as src, tarfile.open(different, "w:gz") as dst:
        for member in src:
            data = io.BytesIO(b"change") if member.name == "uploads/file.txt" else src.extractfile(member)
            dst.addfile(member, data)
    with pytest.raises(recovery.FleetError, match="^recovery_failed$"):
        recovery.verify(different)
    assert hashlib.sha256(db.read_bytes()).digest() == before


def _archive(tmp_path):
    archive = tmp_path / "archive.tar.gz"
    manifest = {
        "format": 2,
        "database": "postgresql",
        "revision": "030",
        "created_at": (datetime.now(UTC) - timedelta(seconds=90)).isoformat(),
    }
    raw = json.dumps(manifest).encode()
    with tarfile.open(archive, mode="w:gz") as stream:
        entry = tarfile.TarInfo("manifest.json")
        entry.size = len(raw)
        stream.addfile(entry, io.BytesIO(raw))
    return archive


def test_external_worker_only_receives_archive_and_must_identify_it(tmp_path, monkeypatch):
    archive = _archive(tmp_path)
    executable = tmp_path / "trusted-handler"
    executable.touch()
    monkeypatch.setenv("FLEET_RECOVERY_RUNNER", str(executable))
    monkeypatch.setenv("FORM_CRM_TOKEN", "console-key")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    response = {
        "database": "postgresql",
        "revision": "030",
        "sha256": digest,
        "checks": list(recovery.CHECKS),
    }

    def run(command, *, stdin, stdout, env, **kwargs):
        assert command == [str(executable)]
        assert not ({"DATABASE_URL", "JWT_SECRET_KEY", "FORM_CRM_TOKEN"} & env.keys())
        assert stdin.read() == archive.read_bytes()
        stdout.write(json.dumps(response).encode())

    monkeypatch.setattr(recovery.subprocess, "run", run)
    report = recovery.verify(archive, expected_sha256=digest)
    assert report["mode"] == "external" and report["rpo_seconds"] >= 90
    assert digest not in json.dumps(report)
    for field, bad in (
        ("database", "sqlite"),
        ("revision", "029"),
        ("sha256", "0" * 64),
        ("checks", ["database"]),
        ("trace", "private runner diagnostics"),
    ):
        with monkeypatch.context() as changed:
            changed.setitem(response, field, bad)
            with pytest.raises(recovery.FleetError, match="^recovery_failed$"):
                recovery.verify(archive)


def test_corruption_or_untrusted_handler_never_starts_a_process(tmp_path, monkeypatch):
    archive = _archive(tmp_path)
    monkeypatch.setattr(
        recovery.subprocess, "run", lambda *args, **kw: pytest.fail("unexpected run")
    )
    with pytest.raises(recovery.FleetError):
        recovery.verify(archive, expected_sha256="0" * 64)
    monkeypatch.setenv("FLEET_RECOVERY_RUNNER", "relative-command")
    with pytest.raises(recovery.FleetError):
        recovery.verify(archive)
    monkeypatch.delenv("FLEET_RECOVERY_RUNNER")
    archive.write_bytes(b"corrupted")
    with pytest.raises(recovery.FleetError):
        recovery.verify(archive)
