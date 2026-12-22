"""Exercise a local update, rollback and move in private temporary SQLite sites.

Run with the project's Python interpreter. No installations, existing site data,
network services, credentials or environment files are needed.
"""
import json
import os
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import uuid
from contextlib import closing
from pathlib import Path

from local_source import copy_files, files, sync
from PIL import Image


def site_environment(site: Path) -> dict[str, str]:
    # Never inherit real credentials, storage paths, plugin or tracing endpoints.
    allowed = {"PATH", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "PATHEXT", "COMSPEC",
               "HOME", "USERPROFILE", "WINDIR", "SYSTEMDRIVE", "LOCALAPPDATA", "APPDATA", "LANG"}
    base = {k: v for k, v in os.environ.items() if k.upper() in allowed}
    return dict(base, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1",
               DATABASE_URL="sqlite+aiosqlite:///" + (site / "site.db").as_posix(),
               UPLOADS_DIR=str(site / "uploads"), CONFIG_DIR=str(site / "config"),
               BACKUPS_DIR=str(site / "backups"), ENVIRONMENT="development",
               SECRET_KEY=secrets.token_hex(24), JWT_SECRET_KEY=secrets.token_hex(24),
               CLICKHOUSE_HOST="", THEME_REVALIDATE_URL="", PLUGIN_HOST_URL="",
               REDIS_URL="redis://127.0.0.1:9",
               MEILISEARCH_URL="http://127.0.0.1:9")


def run(site: Path, *args: str) -> str:
    result = subprocess.run(
        [sys.executable, *args], env=site_environment(site), cwd=site / "core/api",
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
    )
    if result.returncode:
        raise RuntimeError(f"{args[0]} failed: {result.stdout[-600:]} {result.stderr[-1200:]}")
    return result.stdout


def revision(site: Path) -> str:
    with closing(sqlite3.connect(site / "site.db")) as db:
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        return db.execute("SELECT version_num FROM alembic_version").fetchone()[0]


def exercise(temp: Path):
    start = time.monotonic()
    def elapsed(label: str):
        nonlocal start
        end = time.monotonic()
        print(f"{label} ({end-start:.1f}s)", flush=True)
        start = end

    source, site, moved = temp / "release", temp / "site", temp / "new location"
    source.mkdir()
    site.mkdir()
    moved.mkdir()
    copy_files(files(Path(__file__).resolve().parents[2]), source)
    sync(site, source, initial=True)
    password = secrets.token_urlsafe(16)
    run(site, "app/db/init_db.py", "--admin-email", "pilot@example.test", "--admin-password", password)
    head = revision(site)
    elapsed(f"Install source, SQLite {head} and administrator")
    run(site, "-m", "alembic", "downgrade", "015")
    assert revision(site) == "015"
    image = site / "uploads/blog/post.png"
    image.parent.mkdir(parents=True)
    Image.new("RGB", (680, 440), "purple").save(image)
    original = image.read_bytes()
    with closing(sqlite3.connect(site / "site.db")) as db, db:
        db.execute("INSERT INTO media (id,filename,mime_type,size,storage_path,url,uploaded_by) "
                   "VALUES (?, 'post.png','image/png',?,?,'/uploads/blog/post.png',"
                   "(SELECT id FROM users LIMIT 1))", (str(uuid.uuid4()), len(original), str(image)))
    (site / "config").mkdir()
    (site / "config/site-settings.json").write_text('{"siteName":"Pilot"}')
    plugin = Path("plugins/reading-time")
    shutil.copytree(site / "examples" / plugin, site / plugin)
    checkpoint = site / "backups/source-stage3"
    run(site, "scripts/backup.py", "create", "--label", "stage3")
    archive = next((site / "backups").glob("*-stage3.tar.gz"))
    assert json.loads((site / "config/.last-backup.json").read_text())["size_bytes"] == archive.stat().st_size
    elapsed(f"Prepare SQLite {revision(site)} fixture and archive")
    (source / "core/api/release-token.txt").write_text("stage4")
    sync(site, None, checkpoint=checkpoint)
    run(site, "app/db/init_db.py")
    assert revision(site) == head
    run(site, "-m", "alembic", "check")
    elapsed(f"Upgrade to {head} and verify schema")
    (site / "config/site-settings.json").write_text('{"siteName":"Modified"}')
    run(site, "scripts/backup.py", "restore", str(archive), "--yes")
    sync(site, checkpoint)
    assert not (site / "core/api/release-token.txt").exists()
    assert revision(site) == "015"
    assert list((site / "backups").glob("*-pre-restore.tar.gz"))
    assert json.loads((site / "config/site-settings.json").read_text())["siteName"] == "Pilot"
    elapsed("Rollback to 015 with pre-restore backup")
    sync(moved, source, initial=True)
    (moved / "core/api/.env").write_text("SITE_TEST=unchanged")
    run(moved, "scripts/backup.py", "restore", str(archive), "--yes")
    run(moved, "app/db/init_db.py")
    assert revision(moved) == head
    assert (moved / "core/api/.env").read_text() == "SITE_TEST=unchanged"
    assert (moved / plugin / "index.py").read_bytes() == (site / plugin / "index.py").read_bytes()
    elapsed(f"Restore in a new directory and migrate to {head}")
    run(moved, "scripts/generate_media_variants.py")
    with closing(sqlite3.connect(moved / "site.db")) as db:
        media_id, path, variants = db.execute("SELECT id,storage_path,variants FROM media").fetchone()
    assert Path(path) == moved / "uploads/blog/post.png"
    assert image.read_bytes() == Path(path).read_bytes() == original
    copies = json.loads(variants)
    assert [v["width"] for v in copies] == [320, 640, 680]
    for variant in copies:
        with Image.open(moved / variant["url"].lstrip("/")) as preview:
            assert preview.format == "WEBP"
    assert "Generated previews for 0 images" in run(moved, "scripts/generate_media_variants.py")
    # Only touch the relocated copy. Use the ASGI app without external workers.
    run(moved, "-c", """
import sys
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
token = client.post("/api/auth/login", json={"email": "pilot@example.test", "password": sys.argv[1]})
token.raise_for_status()
headers = {"Authorization": "Bearer " + token.json()["access_token"]}
url = "/uploads/blog/post.png"
assert client.get(url).status_code == 200
assert client.delete("/api/media/" + sys.argv[2], headers=headers).status_code == 204
assert client.get(url).status_code == 404
""", password, media_id)
    assert not Path(path).exists() and image.read_bytes() == original
    assert all(not (moved / v["url"].lstrip("/")).exists() for v in copies)
    elapsed("Rebuild WebP twice, serve and delete the moved photo, verify original")


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Run this smoke test without -O")
    with tempfile.TemporaryDirectory(prefix="mdhaps-release-") as root:
        exercise(Path(root).resolve())
