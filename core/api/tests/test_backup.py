"""scripts/backup.py: a backup brings back the database, uploads and config.

Runs against the database of the test run: SQLite locally, PostgreSQL in CI
(pg_dump/pg_restore must be installed there).
"""

import importlib.util
import io
import json
import os
import shutil
import tarfile
from datetime import datetime
from pathlib import Path

import pytest

from app.config import get_settings

_spec = importlib.util.spec_from_file_location(
    "backup_script", Path(__file__).resolve().parents[1] / "scripts" / "backup.py"
)
backup = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(backup)

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


@pytest.fixture(autouse=True)
def isolated_api_env(tmp_path, monkeypatch):
    # Never copy the developer's real .env into the temporary test archives.
    api_dir = tmp_path / "api"
    api_dir.mkdir()
    (api_dir / ".env").write_text("ENVIRONMENT=development\n")
    monkeypatch.setattr(backup, "API_DIR", api_dir)
    monkeypatch.setattr(backup, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(get_settings(), "config_dir", tmp_path / "config")
    monkeypatch.setattr(get_settings(), "uploads_dir", tmp_path / "uploads")


@pytest.fixture
def settings():
    s = get_settings()
    if backup.database_kind(s) == "postgresql" and not shutil.which("pg_dump"):
        if os.environ.get("CI"):
            pytest.fail("pg_dump is required in CI")
        pytest.skip("pg_dump is not installed")
    return s


def test_restore_brings_back_private_form_files_without_publishing_them(api, settings, tmp_path):
    from tests.test_forms import FILE, LEADS, create, definition, field, send, visitor

    client, admin = api
    create(api, definition(field("brief", "file")))
    payload = {**visitor(client), "values": {}}
    assert send(client, payload, ("file_brief", FILE)).status_code == 201
    lead = client.get(LEADS, headers=admin).json()["items"][0]
    detail = f"{LEADS}/{lead['id']}"
    private_url = f"{detail}/files/{lead['files'][0]['id']}"
    saved = backup.create_backup(settings, tmp_path)
    assert client.delete(detail, headers=admin, params={"version": 1}).status_code == 204
    assert client.get(private_url, headers=admin).status_code == 404
    backup.restore_backup(settings, saved, tmp_path)
    assert client.get(private_url, headers=admin).content == FILE[1]
    assert client.get(private_url).status_code == 401
    assert not list(settings.uploads_dir.rglob("*.pdf"))


def test_restore_brings_back_database_uploads_and_config(api, settings, tmp_path):
    client, headers = api
    media = client.post("/api/media/upload", headers=headers,
                        files={"file": ("pic.png", PNG, "image/png")}).json()
    current = client.get("/api/admin/settings", headers=headers).json()
    client.post("/api/admin/settings", headers=headers, json={**current, "siteName": "Before"})

    saved = backup.create_backup(settings, tmp_path)
    assert backup.read_manifest(saved)["database"] == backup.database_kind(settings)
    with tarfile.open(saved) as archive:
        assert archive.extractfile("api.env").read().splitlines() == [b"ENVIRONMENT=development"]
    if os.name != "nt":  # on Windows the installer restricts the backups folder with icacls
        assert saved.stat().st_mode & 0o077 == 0  # holds secrets

    # lose everything
    assert client.delete(f"/api/media/{media['id']}", headers=headers).status_code in (200, 204)
    client.post("/api/admin/settings", headers=headers, json={**current, "siteName": "After"})
    assert client.get(media["url"]).status_code == 404

    safety = backup.restore_backup(settings, saved, tmp_path)

    ids = [m["id"] for m in client.get("/api/media", headers=headers).json()["items"]]
    assert media["id"] in ids
    assert client.get(media["url"]).content == PNG
    assert client.get("/api/admin/settings", headers=headers).json()["siteName"] == "Before"

    # the state before the restore was kept
    assert safety and safety.name.endswith("-pre-restore.tar.gz")
    assert backup.list_backups(tmp_path) == sorted([saved, safety], reverse=True)


def test_site_dir_manifest_describes_selected_release_without_importing_it(api, settings, tmp_path, monkeypatch):
    site = tmp_path / "older"
    app = site / "core/api/app"
    (app / "db").mkdir(parents=True)
    (app / "db/init_db.py").touch()
    (app / "__init__.py").write_text(
        '"""Old release"""\n__version__ = "0.9.8"\nraise RuntimeError("do not import me")\n',
        encoding="utf-8",
    )
    destination = tmp_path / "archives"
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("MDHAPS_OFFSITE_DIR", raising=False)
    monkeypatch.delenv("MDHAPS_BACKUP_KEY_FILE", raising=False)
    monkeypatch.setattr(backup.sys, "argv", [
        "backup.py", "--site-dir", str(site), "--dir", str(destination), "create",
    ])
    assert backup.main() == 0
    archive, = backup.list_backups(destination)
    assert backup.read_manifest(archive)["app_version"] == "0.9.8"


@pytest.mark.parametrize("source", ["", "__version__ = get_version()", "invalid syntax !"])
def test_unknown_site_version_does_not_block_backup_metadata(source):
    app = backup.API_DIR / "app"
    app.mkdir()
    (app / "__init__.py").write_text(source, encoding="utf-8")
    assert backup.site_version() is None


def test_media_library_survives_restore_with_virtual_folder(api, settings, tmp_path):
    from tests.test_media_library import MEDIA, batch, create, listed
    from tests.test_media_variants import image_bytes, upload

    client, headers = api
    raw = image_bytes()
    item = upload(api, raw)
    upload(api, raw, "copy.png")
    key = item["id"]
    create(api, "folder", "Work")
    create(api, "collection", "Portfolio")
    assert batch(api, [key], "move", target="Work").is_success
    assert batch(api, [key], "add", target="Portfolio").is_success
    saved = backup.create_backup(settings, tmp_path)
    assert client.delete(f"{MEDIA}/{key}", headers=headers).status_code == 204
    assert listed(api, duplicates=True)["total"] == 0
    backup.restore_backup(settings, saved, tmp_path)
    restored = listed(api, folder="Work", collection="Portfolio", duplicates=True)
    assert restored["items"][0]["id"] == key
    assert restored["duplicate_groups"][key]["copies"] == 2
    assert client.get(item["url"]).content == raw
    assert client.get(item["variants"][0]["url"]).status_code == 200
    assert batch(api, [key], "webp").json()["processed"] == 1


def test_deleted_original_after_snapshot_stops_before_success_and_rotation(api, settings, offsite, monkeypatch):
    local, remote, key = offsite
    client, headers = api
    media = client.post("/api/media/upload", headers=headers,
                        files={"file": ("pic.png", PNG, "image/png")}).json()
    previous = backup.create_backup(settings, local, keep=1, offsite=remote, key_file=key)
    markers = [settings.config_dir / name for name in (backup.MARKER, backup.OFFSITE_MARKER)]
    before = [path.read_bytes() for path in markers]
    dump = backup.dump_database

    def snapshot_then_delete(*args):
        result = dump(*args)
        assert client.delete(f"/api/media/{media['id']}", headers=headers).status_code == 204
        assert client.get(media["url"]).status_code == 404
        return result

    monkeypatch.setattr(backup, "dump_database", snapshot_then_delete)
    with pytest.raises(backup.BackupError, match="Missing media original"):
        backup.create_backup(settings, local, keep=1, offsite=remote, key_file=key)
    assert backup.list_backups(local) == [previous]
    assert list(remote.glob("*.enc")) == [remote / (previous.name + ".enc")]
    assert [path.read_bytes() for path in markers] == before


@pytest.mark.parametrize("replacement", [None, b"short", b"x" * len(PNG)])
def test_damaged_original_rejected_offline_and_before_restore(api, settings, tmp_path, monkeypatch, replacement):
    client, headers = api
    media = client.post("/api/media/upload", headers=headers, data={"folder": "photos"},
                        files={"file": ("cover.png", PNG, "image/png")}).json()
    original = backup.create_backup(settings, tmp_path)
    damaged = tmp_path / "damaged.tar.gz"
    with tarfile.open(original) as src, tarfile.open(damaged, "w:gz") as dst:
        for member in src:
            data = src.extractfile(member)
            if member.name == media["url"].removeprefix("/"):
                if replacement is None:
                    continue
                member.size = len(replacement)
                data = io.BytesIO(replacement)
            dst.addfile(member, data)
    monkeypatch.setattr(backup, "create_backup", lambda *_a, **_kw: pytest.fail("unexpected safety backup"))
    monkeypatch.setattr(backup, "_restore_tree", lambda *_a: pytest.fail("files replaced"))
    monkeypatch.setattr(backup, "load_database", lambda *_a, **_kw: pytest.fail("database replaced"))
    with pytest.raises(backup.BackupError, match="(?i)media original"):
        with backup._open_backup(None, damaged, verify=True, match_release=True):
            pytest.fail("offline verification accepted an inconsistent backup")
    with pytest.raises(backup.BackupError, match="(?i)media original"):
        backup.restore_backup(settings, damaged, tmp_path)
    assert client.get(media["url"]).content == PNG


def test_restore_into_unpacked_distribution_only_replaces_pristine_placeholders(api, settings, tmp_path):
    if backup.database_kind(settings) != "sqlite":
        pytest.skip("Missing database file is specific to SQLite")
    site = tmp_path / "site"
    client, headers = api
    media = client.post("/api/media/upload", headers=headers,
                        files={"file": ("pic.png", PNG, "image/png")}).json()
    saved = backup.create_backup(settings, tmp_path)
    target = settings.model_copy(update={
        "database_url": f"sqlite+aiosqlite:///{(site / 'data' / 'new.db').as_posix()}",
        "config_dir": site / "config", "uploads_dir": site / "uploads",
    })
    for path in [target.config_dir, target.uploads_dir]:
        path.mkdir(parents=True)
        (path / ".gitkeep").touch()
    plugins = backup.REPO_ROOT / "plugins"
    plugins.mkdir()
    readme = plugins / "README.md"
    shipped = (Path(__file__).resolve().parents[3] / "plugins/README.md").read_bytes()
    readme.write_bytes(shipped)
    other = site / "my-plugins"
    other.mkdir()
    (other / "README.md").write_bytes(shipped)
    with pytest.raises(backup.BackupError, match="not empty"):
        backup.restore_backup(target, saved, tmp_path, plugins_dir=other)
    for path in (readme, plugins / "local.js", target.config_dir / ".gitkeep", target.uploads_dir / "file"):
        path.write_bytes(b"private data")
        with pytest.raises(backup.BackupError, match="not empty"):
            backup.restore_backup(target, saved, tmp_path)
        assert path.read_bytes() == b"private data"
        assert not backup.sqlite_path(target).exists()
        path.unlink()
        readme.write_bytes(shipped)
    assert backup.restore_backup(target, saved, tmp_path, match_release=True) is None
    assert backup.sqlite_path(target).is_file()
    assert (target.uploads_dir / media["url"].removeprefix("/uploads/")).read_bytes() == PNG


def test_pg_media_copy_respects_columns_and_rejects_truncation(settings, tmp_path, monkeypatch):
    dump = tmp_path / "database.dump"
    dump.write_bytes(b"test")
    payload = (b"COPY public.media (size, caption, url, id) FROM stdin;\r\n"
               b"123\tmixed\\tcaption\\nlines\t/uploads/image.png\timg-1\r\n")

    def tool(_, args):
        assert "--data-only" in args and "--table=media" in args
        assert not any(arg.startswith("--dbname") for arg in args)
        path = Path(next(arg[7:] for arg in args if arg.startswith("--file=")))
        path.write_bytes(payload)

    monkeypatch.setattr(backup, "_run_pg_tool", tool)
    columns = ("id", "url", "size")
    with pytest.raises(backup.BackupError, match="Truncated"):
        list(backup._pg_media_rows(settings, dump, "media", columns))
    payload += b"\\.\r\n"
    assert list(backup._pg_media_rows(settings, dump, "media", columns)) == [
        ("img-1", "/uploads/image.png", "123"),
    ]


def test_old_backups_are_pruned(api, settings, tmp_path):
    made = [backup.create_backup(settings, tmp_path, keep=2) for _ in range(3)]
    assert backup.list_backups(tmp_path) == [made[2], made[1]]


@pytest.fixture
def offsite(tmp_path, monkeypatch, settings):
    root = tmp_path / "site"
    local, remote, key = root / "backups", tmp_path / "store", tmp_path / "key"
    local.mkdir(parents=True)
    remote.mkdir()
    (remote / backup.MOUNT_MARKER).touch()
    monkeypatch.setattr(backup, "REPO_ROOT", root)
    monkeypatch.setattr(settings, "backups_dir", local)
    backup.backup_crypto.keygen(key)
    return local, remote, key


def test_verified_encrypted_copy_has_separate_retention_and_recovers_site(api, settings, offsite):
    local, remote, key = offsite
    settings.config_dir.mkdir(exist_ok=True)
    data = settings.config_dir / "settings.json"
    data.write_bytes(b"protected-data")
    allowlist = backup.REPO_ROOT / "plugins/approved.json"
    allowlist.parent.mkdir()
    allowlist.write_text('[{"slug":"reading-time","version":"1.0.0"}]')
    for suffix in ("", "-before-update", "-pre-restore"):
        (remote / f"mdhaps-20240101-030000-000{suffix}.tar.gz.enc").touch()
    path = backup.create_backup(settings, local, keep=1, offsite=remote, key_file=key)
    encrypted = remote / (path.name + ".enc")
    assert {p.name for p in remote.glob("*.enc")} == {
        encrypted.name, "mdhaps-20240101-030000-000-before-update.tar.gz.enc",
        "mdhaps-20240101-030000-000-pre-restore.tar.gz.enc",
    }
    assert not list(remote.glob("*.tar.gz"))
    metadata = json.loads((settings.config_dir / backup.OFFSITE_MARKER).read_text())
    assert datetime.fromisoformat(metadata["completed_at"]).tzinfo
    assert metadata["size_bytes"] == encrypted.stat().st_size
    assert metadata["filename"] == encrypted.name
    assert metadata["api_sha256"] == backup.api_fingerprint()
    assert encrypted.read_bytes() != path.read_bytes()
    path.unlink()
    data.write_bytes(b"changed")
    allowlist.unlink()
    backup.restore_backup(settings, encrypted, None, key_file=key, match_release=True)
    assert data.read_bytes() == b"protected-data"
    assert json.loads(allowlist.read_text()) == [{"slug": "reading-time", "version": "1.0.0"}]
    backup.create_backup(settings, local)
    with tarfile.open(backup.list_backups(local)[0]) as archive:
        assert "config/.last-offsite-backup.json" not in archive.getnames()


def test_failed_export_preserves_previous_copy_status_and_local_archive(api, settings, offsite, monkeypatch):
    local, remote, key = offsite
    previous = backup.create_backup(settings, local, keep=1, offsite=remote, key_file=key)
    status = settings.config_dir / backup.OFFSITE_MARKER
    before = status.read_bytes()
    real_encrypt = backup.backup_crypto.encrypt

    def damaged(source, target, secret):
        digest = real_encrypt(source, target, secret)
        with target.open("ab") as stream:
            stream.write(b"x")
        return digest

    monkeypatch.setattr(backup.backup_crypto, "encrypt", damaged)
    with pytest.raises(ValueError, match="authentication"):
        backup.create_backup(settings, local, keep=1, offsite=remote, key_file=key)
    assert status.read_bytes() == before
    assert len(backup.list_backups(local)) == 2
    assert set(remote.iterdir()) == {remote / backup.MOUNT_MARKER, remote / (previous.name + ".enc")}
    (remote / backup.MOUNT_MARKER).unlink()
    with pytest.raises(backup.BackupError, match="storage unavailable"):
        backup.create_backup(settings, local, offsite=remote, key_file=key)
    with pytest.raises(backup.BackupError, match="Set both"):
        backup.create_backup(settings, local, offsite=remote)
    assert status.read_bytes() == before


def test_wrong_key_release_revision_and_tampering_stop_before_restore(api, settings, offsite, monkeypatch):
    local, remote, key = offsite
    wrong = key.with_name("other")
    backup.backup_crypto.keygen(wrong)
    with pytest.raises(FileExistsError):
        backup.backup_crypto.keygen(key)
    original = backup.create_backup(settings, local, offsite=remote, key_file=key)
    encrypted = remote / (original.name + ".enc")
    monkeypatch.setattr(backup, "load_database", lambda *_a, **_kw: pytest.fail("DB touched"))
    data = settings.config_dir / "settings.json"
    data.write_bytes(b"untouched")
    with pytest.raises(ValueError, match="authentication"):
        backup.restore_backup(settings, encrypted, local, key_file=wrong)
    with pytest.raises(backup.BackupError, match="Expected database revision"):
        backup.restore_backup(settings, encrypted, local, key_file=key, expected_revision="old")
    monkeypatch.setattr(backup, "api_fingerprint", lambda: "other-code")
    with pytest.raises(backup.BackupError, match="API code"):
        backup.restore_backup(settings, encrypted, local, key_file=key, match_release=True)
    encrypted.write_bytes(encrypted.read_bytes()[:-1])
    with pytest.raises(ValueError, match="authentication"):
        backup.restore_backup(settings, encrypted, local, key_file=key)
    assert data.read_bytes() == b"untouched"
    assert backup.list_backups(local) == [original]


def test_offsite_paths_do_not_expose_key_or_mix_local_archives(settings, offsite, monkeypatch):
    local, remote, key = offsite
    for unsafe in (remote / "key", local / "key", settings.config_dir / "key", settings.uploads_dir / "key"):
        with pytest.raises(backup.BackupError, match="key outside"):
            backup.create_backup(settings, local, offsite=remote, key_file=unsafe)
    with pytest.raises(backup.BackupError, match="separate offsite"):
        backup.create_backup(settings, local, offsite=local, key_file=key)
    assert not backup.list_backups(local)
    monkeypatch.delenv("MDHAPS_BACKUP_KEY_FILE", raising=False)
    monkeypatch.delenv("MDHAPS_OFFSITE_DIR", raising=False)
    (backup.API_DIR / ".env").write_text(f"MDHAPS_OFFSITE_DIR={remote}\nMDHAPS_BACKUP_KEY_FILE={key}\n")
    assert backup._storage_paths() == (remote, key)
    monkeypatch.setenv("MDHAPS_OFFSITE_DIR", "relative/path")
    with pytest.raises(backup.BackupError, match="absolute"):
        backup._storage_paths()
    monkeypatch.setenv("MDHAPS_OFFSITE_DIR", "")
    monkeypatch.setenv("MDHAPS_BACKUP_KEY_FILE", "")
    assert backup._storage_paths() == (None, None)


def test_local_verification_rejects_incomplete_files_and_keeps_last_success(api, settings, tmp_path, monkeypatch):
    original = backup.create_backup(settings, tmp_path, label="installation")
    status = settings.config_dir / backup.MARKER
    before = status.read_bytes()
    damaged = tmp_path / "damaged.tar.gz"
    damaged.write_bytes(original.read_bytes()[:-4])
    with pytest.raises(EOFError), backup._open_backup(None, damaged, verify=True):
        pytest.fail("Missing gzip trailer went unnoticed")
    monkeypatch.setattr(backup, "_add_tree", lambda *_: None)
    with pytest.raises(backup.BackupError, match="Missing or invalid uploads"):
        backup.create_backup(settings, tmp_path, label="installation", keep=1)
    assert status.read_bytes() == before
    assert backup.list_backups(tmp_path) == [original]


def test_offline_verify_needs_no_site_and_never_replaces_env(api, settings, offsite, monkeypatch, capsys):
    local, remote, key = offsite
    saved = backup.create_backup(settings, local, offsite=remote, key_file=key)
    archive = remote / (saved.name + ".enc")
    env = backup.API_DIR / ".env"
    original = env.read_bytes()
    env.unlink()
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("MDHAPS_OFFSITE_DIR", str(remote))
    monkeypatch.setenv("MDHAPS_BACKUP_KEY_FILE", str(key))
    args = ["backup.py", "verify", str(archive), "--match-release", "--extract-env"]
    monkeypatch.setattr(backup.sys, "argv", [*args, str(remote / "secret.env")])
    assert backup.main() == 1
    assert "Do not write secrets" in capsys.readouterr().err
    assert not (remote / "secret.env").exists()
    monkeypatch.setattr(backup.sys, "argv", [*args, str(env)])
    assert backup.main() == 0
    assert json.loads(capsys.readouterr().out)["database"] == backup.database_kind(settings)
    assert env.read_bytes() == original
    env.write_text("unchanged")
    assert backup.main() == 1
    assert env.read_text() == "unchanged"


def test_retention_is_per_exact_label(api, settings, tmp_path):
    def previous(label, count):
        files = [tmp_path / f"mdhaps-20240101-030000-{i:03d}{label}.tar.gz" for i in range(count)]
        for path in files:
            path.touch()
        return files

    nights = previous("", 14)
    upgrades = previous("-before-update", 10)
    others = previous("-manual-before-update", 2) + previous("-pre-restore", 2)
    latest = backup.create_backup(settings, tmp_path, label="before-update", keep=10)
    assert set(backup.list_backups(tmp_path)) == {*nights, *upgrades[1:], *others, latest}
    nightly = backup.create_backup(settings, tmp_path, keep=14)
    assert set(backup.list_backups(tmp_path)) == {*nights[1:], *upgrades[1:], *others, latest, nightly}
    backup.create_backup(settings, tmp_path, label="before-update", keep=0)
    assert len(backup.list_backups(tmp_path)) == 14 + 11 + len(others)


def test_relocate_site_preserves_plugins_and_updates_media_paths(api, settings, tmp_path, monkeypatch):
    client, headers = api
    media = client.post("/api/media/upload", headers=headers, data={"folder": "blog"},
                        files={"file": ("cover.png", PNG, "image/png")}).json()
    relative = media["url"].removeprefix("/uploads/")
    original = settings.uploads_dir / relative
    original_plugin = tmp_path / "plugins" / "reading-time"
    original_plugin.mkdir(parents=True)
    (original_plugin / "index.py").write_text("hooks = {}\n")
    saved = backup.create_backup(settings, tmp_path)
    with tarfile.open(saved) as archive:
        assert "config/.last-backup.json" not in archive.getnames()
        assert archive.extractfile("plugins/reading-time/index.py").read().strip() == b"hooks = {}"
    status = json.loads((settings.config_dir / backup.MARKER).read_text())
    assert datetime.fromisoformat(status["completed_at"]).tzinfo
    assert status["size_bytes"] == saved.stat().st_size
    assert set(status) == {"completed_at", "size_bytes", "format"}

    new = tmp_path / "new site"
    monkeypatch.setattr(settings, "uploads_dir", new / "uploads")
    monkeypatch.setattr(settings, "config_dir", new / "config")
    destination = new / "plugins"
    destination.mkdir(parents=True)
    (destination / "old.js").write_text("// old")
    backup.restore_backup(settings, saved, None, plugins_dir=destination)
    assert (destination / "reading-time/index.py").read_text() == "hooks = {}\n"
    assert not (destination / "old.js").exists()
    assert not (settings.config_dir / backup.MARKER).exists()
    assert (settings.uploads_dir / relative).read_bytes() == original.read_bytes() == PNG
    moved = client.put(f"/api/media/{media['id']}", headers=headers, json={"folder": "news"})
    assert moved.status_code == 200, moved.text
    relocated = settings.uploads_dir / moved.json()["url"].removeprefix("/uploads/")
    assert relocated.read_bytes() == PNG and not (settings.uploads_dir / relative).exists()
    assert client.delete(f"/api/media/{media['id']}", headers=headers).status_code == 204
    assert not relocated.exists() and original.read_bytes() == PNG


def test_restore_old_format_leaves_plugins_alone(api, settings, tmp_path):
    recent = backup.create_backup(settings, tmp_path)
    legacy = tmp_path / "legacy.tar.gz"
    with tarfile.open(recent) as src, tarfile.open(legacy, "w:gz") as out:
        for member in src:
            if member.name.startswith("plugins"):
                continue
            data = src.extractfile(member)
            if member.name == "manifest.json":
                payload = json.dumps({**json.load(data), "format": 1}).encode()
                member.size = len(payload)
                data = io.BytesIO(payload)
            out.addfile(member, data)
    marker = tmp_path / "plugins/local.js"
    marker.parent.mkdir()
    marker.write_text("local")
    backup.restore_backup(settings, legacy, None)
    assert marker.read_text() == "local"


def test_failed_restore_and_failure_to_dump_leave_site_unchanged(api, settings, tmp_path, monkeypatch):
    settings.config_dir.mkdir(exist_ok=True)
    file = settings.config_dir / "example.json"
    file.write_text("before")
    saved = backup.create_backup(settings, tmp_path)
    marker = settings.config_dir / backup.MARKER
    before = marker.read_bytes()
    file.write_text("after")

    def fail(*args, **kwargs):
        raise backup.BackupError("no DB")

    monkeypatch.setattr(backup, "load_database", fail)
    with pytest.raises(backup.BackupError, match="no DB"):
        backup.restore_backup(settings, saved, None)
    assert file.read_text() == "after"
    monkeypatch.setattr(backup, "dump_database", fail)
    with pytest.raises(backup.BackupError, match="no DB"):
        backup.create_backup(settings, tmp_path)
    assert marker.read_bytes() == before


def test_restore_refuses_overlaps_and_forged_database_path(api, settings, tmp_path):
    saved = backup.create_backup(settings, tmp_path)
    with pytest.raises(backup.BackupError, match="overlapping"):
        backup.restore_backup(settings, saved, None, plugins_dir=settings.uploads_dir / "plugins")
    with pytest.raises(backup.BackupError, match="overlapping"):
        backup.restore_backup(settings.model_copy(update={"uploads_dir": tmp_path}), saved, None)
    forged = tmp_path / "forged.tar.gz"
    data = json.dumps({**backup.read_manifest(saved), "database_file": "../foreign.db"}).encode()
    with tarfile.open(forged, "w:gz") as out:
        info = tarfile.TarInfo("manifest.json")
        info.size = len(data)
        out.addfile(info, io.BytesIO(data))
    with pytest.raises(backup.BackupError, match="database file"):
        backup.restore_backup(settings, forged, None)


def test_backup_of_another_database_kind_is_refused(api, settings, tmp_path):
    saved = backup.create_backup(settings, tmp_path)
    other = "postgresql" if backup.database_kind(settings) == "sqlite" else "sqlite"
    forged = tmp_path / "forged.tar.gz"
    with tarfile.open(saved) as src, tarfile.open(forged, "w:gz") as dst:
        for member in src.getmembers():
            data = src.extractfile(member)
            if member.name == "manifest.json":
                text = data.read().replace(backup.database_kind(settings).encode(), other.encode())
                member.size = len(text)
                data = io.BytesIO(text)
            dst.addfile(member, data)
    with pytest.raises(backup.BackupError, match="DATABASE_URL"):
        backup.restore_backup(settings, forged, None)


def test_entries_outside_the_target_are_refused(tmp_path):
    evil = tmp_path / "evil.tar.gz"
    with tarfile.open(evil, "w:gz") as archive:
        payload = tmp_path / "payload"
        payload.write_text("x")
        archive.add(payload, arcname="../escaped")
    target = tmp_path / "out"
    target.mkdir()
    with tarfile.open(evil) as archive, pytest.raises(backup.BackupError, match="Unsafe"):
        backup.safe_extract(archive, target)
    assert not (tmp_path / "escaped").exists()


def test_pg_prefers_versioned_tools_and_falls_back_for_new_archive(monkeypatch, tmp_path):
    def which(name, path):
        assert Path(path).parts[-2:] == ("16", "bin")
        return str(Path(path) / name)

    monkeypatch.setattr(backup.shutil, "which", which)
    assert Path(backup._pg_tool("pg_dump", 16)).parent.name == "bin"
    archive = tmp_path / "database.dump"
    monkeypatch.setattr(backup.subprocess, "run", lambda args, **kwargs:
                        backup.subprocess.CompletedProcess(args, returncode=1))
    assert backup._pg_tool("pg_restore", 16, archive) == "pg_restore"


def test_pg_different_revision_stops_before_files_or_safety_backup(monkeypatch, tmp_path):
    settings = get_settings().model_copy(update={
        "database_url": "postgresql+asyncpg://user:private@localhost/test",
    })

    def dump(_settings, target):
        target.write_bytes(b"pg dump")
        return "database.dump"

    monkeypatch.setattr(backup, "dump_database", dump)
    monkeypatch.setattr(backup, "_dump_revision", lambda *_args, **_kw: "015")
    # This synthetic revision-only dump contains no readable PostgreSQL tables.
    monkeypatch.setattr(backup, "_verify_media", lambda *_args: None)
    saved = backup.create_backup(settings, tmp_path)
    current = settings.config_dir / "local.json"
    current.write_text("unchanged")
    monkeypatch.setattr(backup, "create_backup", lambda *_a, **_kw: pytest.fail("safety backup"))
    monkeypatch.setattr(backup, "_restore_tree", lambda *_a: pytest.fail("files replaced"))
    monkeypatch.setattr(backup, "load_database", lambda *_a, **_kw: pytest.fail("DB replaced"))
    monkeypatch.setattr(backup, "_server_major", lambda _: 16)
    monkeypatch.setattr(backup, "_pg_tool", lambda name, *_: name)
    revision = b"015"

    def tool(_settings, args):
        assert "private" not in " ".join(args)
        if args[0] == "psql":
            return b"versioned\n" if "to_regclass" in args[-1] else b"019\n"
        assert args[0] == "pg_restore"
        assert {"--file=-", "--data-only", "--schema=public", "--table=alembic_version"} <= set(args)
        return b"COPY public.alembic_version (version_num) FROM stdin;\r\n" + revision + b"\r\n\\.\r\n"

    monkeypatch.setattr(backup, "_run_pg_tool", tool)
    for safety in (tmp_path, None):
        with pytest.raises(backup.BackupError, match="separate empty PostgreSQL database"):
            backup.restore_backup(settings, saved, safety)
    assert current.read_text() == "unchanged"
    revision = b"019"
    backup._check_pg_target(settings, tmp_path / "database.dump")


def test_pg_empty_target_and_legacy_schemas(monkeypatch, tmp_path):
    settings = get_settings().model_copy(update={"database_url": "postgresql+asyncpg://localhost/test"})
    monkeypatch.setattr(backup, "_server_major", lambda _: 16)
    monkeypatch.setattr(backup, "_pg_tool", lambda name, *_: name)
    responses = {"psql": b"empty\n"}
    monkeypatch.setattr(backup, "_run_pg_tool", lambda _, args: responses[args[0]])
    source = tmp_path / "database.dump"
    backup._check_pg_target(settings, source)
    responses.update(psql=b"unversioned", pg_restore=b"\\restrict abc\nCREATE TABLE t(a int);\n\\unrestrict abc\n",
                     pg_dump=b"\\restrict xyz\nCREATE TABLE t(a int);\n\\unrestrict xyz\n")
    backup._check_pg_target(settings, source)
    responses["pg_dump"] += b"CREATE TABLE extra(id int);\n"
    with pytest.raises(backup.BackupError, match="empty PostgreSQL"):
        backup._check_pg_target(settings, source)


@pytest.mark.parametrize("newline", [b"\n", b"\r\n"])
def test_pg17_restore_to_16_only_changes_the_generated_header(monkeypatch, tmp_path, newline):
    settings = get_settings().model_copy(update={
        "database_url": "postgresql+asyncpg://user:private@localhost/test",
    })
    header = newline.join([
        b"--", b"-- PostgreSQL database dump", b"--", b"", b"\\restrict abc123", b"",
        b"SET statement_timeout = 0;", b"SET lock_timeout = 0;",
        b"SET idle_in_transaction_session_timeout = 0;", b"SET transaction_timeout = 0;", b"",
    ])
    payload = b"COPY example (value) FROM stdin;\nSET transaction_timeout = 0;\n\xff\n\\.\n"
    scripts = []

    def run_pg_tool(_settings, args):
        assert "private" not in " ".join(args)
        if "--version" in args:
            return b"pg_restore (PostgreSQL) 17.6"
        script = Path(next(arg[7:] for arg in args if arg.startswith("--file=")))
        if args[0] == "pg_restore":
            assert "--clean" in args and "--if-exists" in args
            script.write_bytes(header + payload)
        else:
            assert args[0] == "psql"
            assert {"-X", "--single-transaction", "--set=ON_ERROR_STOP=on"} <= set(args)
            scripts.append(script.read_bytes())

    monkeypatch.setattr(backup, "_run_pg_tool", run_pg_tool)
    monkeypatch.setattr(backup, "_server_major", lambda settings: 16)
    monkeypatch.setattr(backup, "_pg_tool", lambda name, major, archive: name)
    backup.load_database(settings, tmp_path / "database.dump")
    assert scripts == [header.replace(b"SET transaction_timeout", b"--  transaction_timeout") + payload]


def test_unknown_pg_header_is_rejected_before_any_sql_runs(monkeypatch, tmp_path):
    def fake_restore(_settings, args):
        assert args[0] == "pg_restore"
        script = Path(next(arg[7:] for arg in args if arg.startswith("--file=")))
        script.write_bytes(b"COPY example (value) FROM stdin;\nSET transaction_timeout = 0;\n\\.\n")

    monkeypatch.setattr(backup, "_run_pg_tool", fake_restore)
    with pytest.raises(backup.BackupError, match="preamble"):
        backup._restore_pre17(get_settings(), ["pg_restore"], tmp_path / "database.dump")
