"""Local fleet smoke tests. No running processes or external services required."""
import hashlib
import json
import runpy
import sqlite3
import tarfile
from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from dotenv import dotenv_values

from app.services import fleet_ops as ops


def _update_version(file):
    manifest = json.loads(file.read_text("utf8"))
    manifest["version"] = "2.0.1"
    file.write_text(json.dumps(manifest), "utf8")


def test_domain_transfer_files_in_fleet_install_and_cms_update(tmp_path, monkeypatch):
    required = runpy.run_path(str(ops.SOURCE / "deploy/installers/local_source.py"))["REQUIRED"]
    transfer = {
        "core/api/app/api/mdhaps-ownership.php",
        "core/api/app/api/transfer_domain.py",
        "core/api/app/services/domain_migration.py",
        "core/api/app/services/domain_proof.py",
        "core/api/app/services/transfer_images.py",
        "core/api/app/services/transfer_stage.py",
        "core/api/scripts/export_wordpress.py",
        "core/api/requirements.txt",
    }
    for key in (*required, *transfer):
        target = tmp_path / key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ops.SOURCE / key).read_bytes())
    for other in ("core/api/app/api/other.php", "core/api/scripts/mdhaps-ownership.php"):
        (tmp_path / other).write_text("unrelated file")
    monkeypatch.setenv("FLEET_RELEASE_DIR", str(tmp_path))
    for component in ("all", "cms"):
        files = ops._release(component, "default")
        assert not transfer - files.keys()
        assert {key for key in files if key.endswith(".php")} == {
            "core/api/app/api/mdhaps-ownership.php"
        }
        assert "dnspython==" in files["core/api/requirements.txt"].read_text("utf8")


def test_installation_and_maintenance_are_isolated(tmp_path, monkeypatch):
    # No environment inherited from the control plane, including nested fleet access.
    monkeypatch.delenv("FLEET_RELEASE_DIR", raising=False)
    monkeypatch.delenv("FLEET_TLS_MODE", raising=False)
    monkeypatch.setenv("FLEET_DIR", str(tmp_path))
    monkeypatch.setenv("JWT_SECRET_KEY", "not-for-children")
    monkeypatch.setattr(ops, "_health", lambda _ports: "offline")
    a = {
        "id": "journal",
        "name": "Журнал",
        "template": "default",
        "domain": "journal.test",
        "provision_id": "a" * 32,
    }
    b = {"id": "studio", "name": "Бюро", "template": "studio", "domain": None}
    first = ops.execute(tmp_path, a, "create")
    second = ops.execute(tmp_path, b, "create")
    assert first["url"].startswith("http://journal.localhost:")
    assert first["admin_url"] != second["admin_url"]
    assert first["certificate"]["status"] == "pending"
    assert not first["last_backup_at"]
    one = tmp_path / "sites/journal"
    two = tmp_path / "sites/studio"
    private = tmp_path / "private/journal.json"
    original = private.read_bytes()
    assert ops.execute(tmp_path, a, "create") == first
    assert private.read_bytes() == original
    with pytest.raises(ops.FleetError, match="invalid_site"):
        ops.execute(tmp_path, dict(a, provision_id="b" * 32), "create")
    assert a["provision_id"] not in str(first)
    assert json.loads(private.read_text())["password"] not in str(first)
    assert (one / "Caddyfile").read_text().startswith("https://journal.test")
    assert not (two / "Caddyfile").exists()
    env1, env2 = (dotenv_values(site / "core/api/.env") for site in (one, two))
    assert env1["SEARCH_ENABLED"] == env2["SEARCH_ENABLED"] == "false"
    for key in ("JWT_SECRET_KEY", "SECRET_KEY", "PLUGIN_HOST_SECRET"):
        assert env1[key] != env2[key] and env1[key] != "not-for-children"
    assert "FLEET_DIR" not in env1 and "FLEET_DIR" not in env2
    assert not (one / "core/api/.env.local").exists()
    for path, slug in ((one, "welcome"), (two, "house")):
        with closing(sqlite3.connect(path / "data/site.db")) as db:
            entries = {row[0] for row in db.execute("SELECT slug FROM content")}
            assert entries & {"welcome", "house"} == {slug}
            if slug == "house":
                assert db.execute("SELECT COUNT(*) FROM content_translations").fetchone()[0] == 54
    (one / "content/uploads/own.txt").write_text("journal")
    assert not (two / "content/uploads/own.txt").exists()
    snap = ops.execute(tmp_path, a, "backup")
    archives = ops.backups(tmp_path, "journal")
    assert snap["backup_count"] == len(archives) == 1 and snap["last_backup_at"]
    assert not ops.backups(tmp_path, "studio")
    with tarfile.open(one / "backups" / archives[0]["name"]) as tar:
        assert tar.extractfile("uploads/own.txt").read() == b"journal"
        assert {"database.sqlite", "config/site-settings.json", "plugins/seo/plugin.json"} <= set(
            tar.getnames()
        )
    # Use a test release with one modified version per component.
    source = tmp_path / "release"
    files = ops._release("all", "default")
    for name, src in files.items():
        if name.startswith("plugins/"):
            name = "examples/" + name
        dst = source / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())
    (source / "core/api/.env").write_text("SECRET_KEY=other_site")
    (source / "core/api/credentials.json").write_text("not an application file")
    for filename in (
        "package.json",
        "themes/default/theme.json",
        "examples/plugins/seo/plugin.json",
    ):
        _update_version(source / filename)
    monkeypatch.setenv("FLEET_RELEASE_DIR", str(source))
    current = ops.execute(tmp_path, a, "update_theme")
    assert current["theme_version"] == "2.0.1"
    assert current["cms_version"] == first["cms_version"]
    assert current["plugins_version"] == first["plugins_version"]
    assert current["restart_required"]
    current = ops.execute(tmp_path, a, "update_plugins")
    assert "seo 2.0.1" in current["plugins_version"]
    # Preserve the 1.x rejection case explicitly, even when the bundled
    # theme now supports 2.0. Also test the new exclusive upper bound.
    installed = one / "themes/default/theme.json"
    theme = ops._read(installed)
    cms = source / "package.json"
    candidate = ops._read(cms)
    legacy = {**theme, "requires": {**theme["requires"], "cms": ">=1.8.0 <2.0.0"}}
    for manifest, target in [(legacy, "2.0.1"), (theme, "2.1.0")]:
        ops._write(installed, manifest)
        ops._write(cms, {**candidate, "version": target})
        with pytest.raises(ops.FleetError, match="extension_incompatible"):
            ops.execute(tmp_path, a, "update_cms")
        assert ops.execute(tmp_path, a, "check") == current
    ops._write(cms, candidate)
    current = ops.execute(tmp_path, a, "update_cms")
    assert current["cms_version"] == "2.0.1"
    assert current["backup_count"] == 4
    assert not (one / "core/api/credentials.json").exists()
    assert dotenv_values(one / "core/api/.env") == env1
    assert ops.execute(tmp_path, b, "check") == second
    # Same release does not silently clear the outstanding restart.
    assert ops.execute(tmp_path, a, "update_cms")["restart_required"]
    a["domain"] = None
    assert ops.execute(tmp_path, a, "domain")["certificate"]["status"] == "none"
    assert not (one / "Caddyfile").exists()
    with pytest.raises(ops.FleetError):
        ops.execute(tmp_path, b, "create")
    # A broken migration cannot alter the original SQLite database or code.
    migration = source / "core/api/alembic/versions/bad.py"
    migration.write_text("raise ValueError('invalid migration')")
    database = one / "data/site.db"
    before = hashlib.sha256(database.read_bytes()).digest()
    with pytest.raises(ops.FleetError, match="update_failed"):
        ops.execute(tmp_path, a, "update_cms")
    assert hashlib.sha256(database.read_bytes()).digest() == before
    assert not (one / migration.relative_to(source)).exists()
    migration.unlink()
    env_script = source / "core/api/alembic/env.py"
    with env_script.open("a") as out:
        out.write("\n# New Alembic environment\n")
    assert ops.execute(tmp_path, a, "update_cms")["restart_required"]
    assert (one / env_script.relative_to(source)).read_bytes() == env_script.read_bytes()
    with closing(sqlite3.connect(database)) as db:
        assert db.execute("SELECT COUNT(*) FROM content WHERE slug='welcome'").fetchone()[0] == 1


@pytest.mark.parametrize("template, inactive", [("default", "studio"), ("studio", "default")])
def test_upgrade_before_forms_keeps_frozen_workspace_in_sync(
    tmp_path, monkeypatch, template, inactive
):
    # A pre-forms installation has neither the shared package nor the new dependency
    # in either theme. Use the actual workspace files from this release.
    monkeypatch.delenv("FLEET_RELEASE_DIR", raising=False)
    release, site = tmp_path / "release", tmp_path / "site"
    for key, src in ops._release("all", template).items():
        if (
            src.name in {"package.json", "theme.json", "pnpm-lock.yaml", "pnpm-workspace.yaml"}
            or key == "core/api/app/db/init_db.py"
            or key.startswith("packages/forms/")
        ):
            out = release / key
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(src.read_bytes())
    for name in (template, inactive):
        (release / f"themes/{name}/page.tsx").write_text("new page")
    monkeypatch.setenv("FLEET_RELEASE_DIR", str(release))
    backups = []
    monkeypatch.setattr(ops, "_backup", lambda path, label: backups.append(label))
    info = {"template": template, "managed": [], "restart_required": False}
    for key, src in ops._release("all", template).items():
        if key.startswith("packages/forms/"):
            continue
        previous = site / key
        previous.parent.mkdir(parents=True, exist_ok=True)
        if key in ops.THEME_PACKAGES:
            manifest = ops._read(src)
            assert manifest["dependencies"].pop("@mdhaps/forms") == "workspace:*"
            ops._write(previous, manifest)
        elif key == "pnpm-lock.yaml":
            previous.write_text("old lockfile")
        elif src.name == "page.tsx":
            previous.write_text("installed page")
        else:
            previous.write_bytes(src.read_bytes())
        info["managed"].append(key)
    ops._write(site / "instance.json", info)
    with pytest.raises(ops.FleetError, match="update_failed"):
        ops._update(site, info, "theme")
    other = f"themes/{inactive}/package.json"
    info["managed"].remove(other)
    with pytest.raises(ops.FleetError, match="update_failed"):
        ops._update(site, info, "cms")
    info["managed"].append(other)
    assert not backups
    assert (site / "pnpm-lock.yaml").read_text() == "old lockfile"

    ops._update(site, info, "cms")
    for key in (
        *ops.THEME_PACKAGES,
        "pnpm-lock.yaml",
        "packages/forms/package.json",
        "packages/forms/PublicForm.tsx",
    ):
        assert (site / key).read_bytes() == (release / key).read_bytes()
    for name in (template, inactive):
        assert (site / f"themes/{name}/page.tsx").read_text() == "installed page"
    ops._update(site, info, "theme")
    assert (site / f"themes/{template}/page.tsx").read_text() == "new page"
    assert (site / f"themes/{inactive}/page.tsx").read_text() == "installed page"

    # Preserve a locally edited manifest, including a change to the inactive theme.
    custom = {**ops._read(site / other), "description": "local changes"}
    ops._write(site / other, custom)
    with pytest.raises(ops.FleetError, match="update_failed"):
        ops._update(site, ops._read(site / "instance.json"), "cms")
    assert ops._read(site / other) == custom
    assert backups == ["before-update", "before-update"]


@pytest.mark.parametrize("slug", ["../escape", "a/b", r"a\b", "fleet", "COM1", "aux", "."])
def test_invalid_site_cannot_run(tmp_path, slug):
    with pytest.raises(ops.FleetError, match="invalid_site"):
        ops.execute(tmp_path, {"id": slug, "name": "Site", "template": "default"}, "create")
    assert not list(tmp_path.iterdir())


def test_certificate_is_local_and_domain_bound(tmp_path, monkeypatch):
    monkeypatch.delenv("FLEET_TLS_MODE", raising=False)
    (tmp_path / "tls").mkdir()
    ports = {"theme": 12001, "admin": 12002, "api": 12003}
    ops._domain(tmp_path, "media.example", ports)
    assert "privkey.pem" in (tmp_path / "Caddyfile").read_text("utf8")
    assert ops._certificate(tmp_path, "media.example")["status"] == "pending"
    (tmp_path / "tls/fullchain.pem").write_text("invalid")
    assert ops._certificate(tmp_path, "media.example")["status"] == "error"
    now = datetime.now(UTC)
    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(x509.oid.NameOID.COMMON_NAME, "media.example")])
    for until, expected in ((30, "valid"), (-1, "expired")):
        cert = (
            x509.CertificateBuilder()
            .issuer_name(subject)
            .subject_name(subject)
            .public_key(key.public_key())
            .serial_number(123)
            .not_valid_before(now - timedelta(days=10))
            .not_valid_after(now + timedelta(days=until))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("media.example")]), False)
            .sign(key, hashes.SHA256())
        )
        (tmp_path / "tls/fullchain.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        assert ops._certificate(tmp_path, "other.example")["status"] == "error"
        if expected == "valid":
            assert ops._certificate(tmp_path, "media.example")["status"] == "error"
            monkeypatch.setenv("FLEET_TLS_MODE", "automatic")
            ops._domain(tmp_path, "media.example", ports)
            assert "privkey" not in (tmp_path / "Caddyfile").read_text("utf8")
            assert ops._certificate(tmp_path, "media.example")["status"] == "valid"
            monkeypatch.delenv("FLEET_TLS_MODE")
            (tmp_path / "tls/privkey.pem").write_bytes(
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
            )
        assert ops._certificate(tmp_path, "media.example")["status"] == expected
