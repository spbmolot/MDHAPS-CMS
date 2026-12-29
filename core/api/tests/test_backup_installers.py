"""Release copy and readiness checks shared by Linux and Windows installers."""

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

INSTALLERS = Path(__file__).resolve().parents[3] / "deploy" / "installers"
_spec = importlib.util.spec_from_file_location("local_source", INSTALLERS / "local_source.py")
release = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(release)


def write(root: Path, name: str, content: str):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def test_local_install_update_and_rollback_are_separate_from_site_data(tmp_path):
    source, site = tmp_path / "my release", tmp_path / "new site"
    site.mkdir()
    for path in release.REQUIRED:
        write(source, path, "v1")
    personal = ["core/api/.env", "core/api/.env.backup.2026", "core/api/venv/bin/python",
                "content/uploads/private.png", "plugins/custom/index.py", "backups/old.tar.gz",
                "core/api/content/cache/file", "core/admin/.next/config.js", "config/site-settings.json",
                "core/api/.mypy_cache/3.12/app.meta.json",
                "e2e-data/uploads/private.png", "data/mdhaps.db", "core/api/local.db"]
    for path in personal:
        write(source, path, "private")
    release.sync(site, source, initial=True)
    assert all(not (site / path).exists() for path in personal)
    assert (site / "package.json").read_text() == "v1"
    assert not (site / ".git").exists()

    for path in personal:
        write(site, path, "site data")
    override = write(site, "themes/studio/local.ts", "my theme")
    write(source, "package.json", "v2")
    migration = "core/api/alembic/versions/new.py"
    write(source, migration, "upgrade")
    release.sync(site, None, check=True)
    assert (site / "package.json").read_text() == "v1"
    checkpoint = site / "backups/source-test"
    release.sync(site, None, checkpoint=checkpoint)
    assert (site / "package.json").read_text() == "v2"
    assert (site / migration).exists()
    assert all(not (checkpoint / path).exists() for path in personal)

    release.sync(site, checkpoint)
    assert (site / "package.json").read_text() == "v1"
    assert not (site / migration).exists()
    assert override.read_text() == "my theme"
    assert all((site / path).read_text() == "site data" for path in personal)
    # The saved source still refers to the release directory, not the emergency snapshot.
    release.sync(site, None)
    assert (site / "package.json").read_text() == "v2"


def test_interrupted_update_can_remove_new_migrations_on_rollback(tmp_path, monkeypatch):
    source, site = tmp_path / "release", tmp_path / "site"
    site.mkdir()
    for path in release.REQUIRED:
        write(source, path, "v1")
    release.sync(site, source, initial=True)
    migration = "core/api/alembic/versions/unfinished.py"
    write(source, migration, "v2")
    checkpoint = site / "backups/source-before-failure"
    copy = release.copy_files

    def fail_after_migration(files, target):
        if target == site:
            copy({migration: files[migration]}, target)
            raise OSError("disk full")
        copy(files, target)

    with monkeypatch.context() as patch:
        patch.setattr(release, "copy_files", fail_after_migration)
        with pytest.raises(OSError, match="disk full"):
            release.sync(site, None, checkpoint=checkpoint)
    assert (site / migration).exists()
    release.sync(site, checkpoint)
    assert not (site / migration).exists()


def test_release_copy_requires_explicit_trusted_source_on_first_install(tmp_path):
    with pytest.raises(ValueError, match="MDHAPS_SOURCE_DIR"):
        release.sync(tmp_path, None)
    with pytest.raises(ValueError, match="distinct"):
        release.sync(tmp_path, tmp_path)
    incomplete = tmp_path / "code"
    incomplete.mkdir()
    site = tmp_path / "site"
    site.mkdir()
    with pytest.raises(ValueError, match="Missing release"):
        release.sync(site, incomplete, initial=True)
    assert not list(site.iterdir())


def test_unpacked_archive_selects_its_own_source(tmp_path):
    """Run only the platform's source selection, without installing packages or touching services."""
    source, site = tmp_path / "unpacked release", tmp_path / "new installation"
    site.mkdir()
    for path in release.REQUIRED:
        write(source, path, "release")
    scripts = source / "deploy/installers"
    scripts.mkdir(parents=True)
    shutil.copy2(INSTALLERS / "local_source.py", scripts)
    env = dict(os.environ, INSTALL_DIR=str(site), TEST_PYTHON=sys.executable)
    env.pop("MDHAPS_SOURCE_DIR", None)
    if os.name == "nt":
        script = (INSTALLERS / "install.ps1").read_text(encoding="utf-8-sig")
        selection = script[script.index("$copier = $null"):script.index("if ($copier) {")]
        probe = scripts / "checkout.ps1"
        probe.write_text(
            '$ErrorActionPreference = "Stop"\n$installDir = $env:INSTALL_DIR\n' + selection
            + 'if (-not $copier) { throw "Missing source" }\n'
            + '& $env:TEST_PYTHON -I $copier $installDir --initial\nexit $LASTEXITCODE\n',
            encoding="utf-8-sig",
        )
        command = ["powershell.exe", "-NoProfile", "-File", str(probe)]
    else:
        script = (INSTALLERS / "install.sh").read_text(encoding="utf-8")
        selection = script[script.index('LOCAL_COPIER=""'):script.index('if [ -n "$LOCAL_COPIER" ]')]
        probe = write(scripts, "checkout.sh", 'set -eu\n' + selection
                      + 'test -n "$LOCAL_COPIER"\n"$TEST_PYTHON" -I "$LOCAL_COPIER" "$INSTALL_DIR" --initial\n')
        command = ["bash", str(probe)]
    subprocess.run(command, env=env, cwd=tmp_path, check=True, timeout=30)
    assert (site / "package.json").read_text() == "release"
    assert (site / "backups/local-release.json").is_file()


@pytest.mark.parametrize("name", ["install.sh", "install.ps1", "update.sh", "update.ps1"])
def test_deployment_requires_ready_instead_of_liveness(name):
    text = (INSTALLERS / name).read_text(encoding="utf-8-sig")
    check = next(line for line in text.splitlines() if 'check "API"' in line or 'Test-Url "API"' in line)
    assert "/api/health/ready" in check
    if name.startswith("install"):
        # Checks must return nonzero before the installer prints its success message.
        handling = text[text.index(check):text.index("Установка завершена")]
        assert 'die "Установка не прошла' in handling or 'Stop-Install "Установка не прошла' in handling
    else:
        stop = 'systemctl stop "${SERVICES[@]}"' if name.endswith(".sh") else "Stop-Service -Name"
        assert text.index(stop) < text.index("create --label before-update") < text.index("pip install")
        hint = text[text.index("PostgreSQL: при смене схемы"):text.index("backup.py restore")]
        assert "DATABASE_URL" in hint and "пустой БД" in hint
        assert "docs/ru/recovery.md" in text.replace("\\", "/")
