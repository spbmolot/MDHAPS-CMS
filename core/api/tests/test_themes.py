"""Theme discovery and theme settings API."""

import asyncio
import json
import os
from pathlib import Path

import pytest

from app.config import get_settings
from app.services import themes
from app.services.themes import themes_dir


@pytest.fixture(autouse=True)
def clean_theme_settings():
    """theme-settings.json lives in the shared CONFIG_DIR: reset it per test."""
    path = get_settings().config_dir / "theme-settings.json"
    if path.exists():
        path.unlink()
    yield
    if path.exists():
        path.unlink()


def test_public_theme_files_are_read_outside_the_event_loop(api, monkeypatch):
    from app.api import themes as api_themes

    client, _ = api
    original = api_themes.load_theme_settings
    reads = []

    def check_io(settings):
        with pytest.raises(RuntimeError, match="no running event loop"):
            asyncio.get_running_loop()
        reads.append(True)
        return original(settings)

    monkeypatch.setattr(api_themes, "load_theme_settings", check_io)
    assert client.get("/api/settings/theme").status_code == 200
    assert reads


def test_public_theme_settings_no_auth(api):
    client, _ = api
    response = client.get("/api/settings/theme")
    assert response.status_code == 200
    data = response.json()
    assert data["theme"] == "default"
    # Defaults come from themes/default/theme.json (settings.footerText.default)
    assert data["footerText"] == "© 2025 MDHAPS CMS"
    assert data["socialLinks"] == []
    assert data["menus"] == {}


def _manifest(directory, name):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "theme.json"
    fields = {
        "footerText": {"default": name},
        "socialLinks": {"default": [{"label": "Home", "url": "/"}]},
    }
    path.write_text(json.dumps({"settings": fields}), encoding="utf-8")
    return path


def test_public_settings_read_only_the_active_manifest_once(api, tmp_path, monkeypatch):
    client, _ = api
    monkeypatch.setenv("THEMES_DIR", str(tmp_path))
    default = _manifest(tmp_path / "default", "Default")
    studio = _manifest(tmp_path / "studio", "Studio")
    reads = []
    original = themes._read_defaults

    def record(stream):
        reads.append(Path(stream.name))
        return original(stream)

    monkeypatch.setattr(themes, "_read_defaults", record)
    url = "/api/settings/theme"
    first = client.get(url)
    assert first.headers["cache-control"] == "no-cache"
    assert first.json()["footerText"] == "Default"
    assert client.get(url).json() == first.json()
    settings = get_settings()
    themes.save_theme_settings(settings, {"active": "default", "overrides": {"siteName": "New"}})
    assert client.get(url).json()["siteName"] == "New"
    assert reads == [default]
    themes.save_theme_settings(settings, {"active": "studio"})
    assert client.get(url).json()["footerText"] == "Studio"
    assert reads == [default, studio]
    # A mutable response cannot change the values observed by another reader.
    themes.public_theme_defaults(settings, "studio")["socialLinks"].clear()
    assert client.get(url).json()["socialLinks"] == [{"label": "Home", "url": "/"}]


def test_public_defaults_follow_replacement_and_disappearance(tmp_path, monkeypatch):
    monkeypatch.setenv("THEMES_DIR", str(tmp_path))
    path = _manifest(tmp_path / "default", "First")

    def footer():
        return themes.public_theme_defaults(get_settings(), "default").get("footerText")

    assert footer() == "First"
    old = path.stat()
    replacement = _manifest(tmp_path / "incoming", "Other")
    os.utime(replacement, ns=(old.st_atime_ns, old.st_mtime_ns))
    replacement.replace(path)
    assert footer() == "Other"
    _manifest(path.parent, "Edited in place")
    assert footer() == "Edited in place"

    original = Path.open

    def deny_manifest(self, *args, **kwargs):
        if self == path:
            raise PermissionError
        return original(self, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", deny_manifest)
        assert footer() is None
    assert footer() == "Edited in place"
    for invalid in (
        b"\xff",
        b"{",
        b"[]",
        b'{"settings":[1]}',
        b'{"settings":{"socialLinks":{"default":[{}]}}}',
    ):
        path.write_bytes(invalid)
        assert footer() is None
    _manifest(path.parent, "Restored")
    assert footer() == "Restored"
    path.unlink()
    assert footer() is None
    path.mkdir()
    assert footer() is None


def test_public_defaults_do_not_cache_a_concurrent_edit(tmp_path, monkeypatch):
    monkeypatch.setenv("THEMES_DIR", str(tmp_path))
    path = _manifest(tmp_path / "default", "First")
    original = themes._read_defaults

    def edit_while_reading(stream):
        before = original(stream)
        _manifest(path.parent, "Updated")
        return before

    with monkeypatch.context() as patch:
        patch.setattr(themes, "_read_defaults", edit_while_reading)
        assert themes.public_theme_defaults(get_settings(), "default") == {}
    assert themes.public_theme_defaults(get_settings(), "default")["footerText"] == "Updated"


def test_public_defaults_require_exact_installed_name(tmp_path, monkeypatch):
    root = tmp_path / "installed"
    monkeypatch.setenv("THEMES_DIR", str(root))
    _manifest(root / "default", "Installed")
    _manifest(tmp_path / "outside", "Unrelated")
    for name in ("DEFAULT", "../outside", r"..\outside", str(tmp_path / "outside"), "default/.", ""):
        assert themes.public_theme_defaults(get_settings(), name) == {}
    monkeypatch.setenv("THEMES_DIR", str(tmp_path / "missing"))
    assert themes.public_theme_defaults(get_settings(), "default") == {}


def test_public_defaults_reject_linked_paths(tmp_path, monkeypatch):
    root = tmp_path / "installed"
    monkeypatch.setenv("THEMES_DIR", str(root))
    (root / "default").mkdir(parents=True)
    other = _manifest(tmp_path / "outside", "Unrelated")
    try:
        (root / "default" / "theme.json").symlink_to(other)
        (root / "studio").symlink_to(other.parent, target_is_directory=True)
    except OSError:
        pytest.skip("Creating symbolic links is not permitted here")
    for name in ("default", "studio"):
        assert themes.public_theme_defaults(get_settings(), name) == {}


def test_list_themes_requires_admin(api):
    client, _ = api
    assert client.get("/api/themes").status_code in (401, 403)


def test_list_themes_finds_default(api):
    client, headers = api
    response = client.get("/api/themes", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["active"] == "default"
    names = [t["name"] for t in data["themes"]]
    assert "default" in names
    default = next(t for t in data["themes"] if t["name"] == "default")
    assert default["active"] is True
    for name in ("default", "studio"):
        package = themes_dir(get_settings()) / name / "package.json"
        theme = next(t for t in data["themes"] if t["name"] == name)
        assert theme["version"] == json.loads(package.read_text(encoding="utf-8"))["version"]


def test_activate_unknown_theme_404(api):
    client, headers = api
    response = client.put("/api/themes/active", headers=headers, json={"name": "no-such-theme"})
    assert response.status_code == 404


def test_update_settings_merge_semantics(api):
    client, headers = api

    response = client.put(
        "/api/settings/theme",
        headers=headers,
        json={"siteName": "My Site", "menus": {"main": [{"label": "Home", "url": "/"}]}},
    )
    assert response.status_code == 200
    assert response.json()["siteName"] == "My Site"

    # A second PUT with only footerText must not wipe siteName or menus
    response = client.put(
        "/api/settings/theme",
        headers=headers,
        json={"footerText": "Custom footer"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["siteName"] == "My Site"
    assert data["footerText"] == "Custom footer"
    assert data["menus"]["main"] == [{"label": "Home", "url": "/"}]

    # The public endpoint serves the same merged values without auth
    public = client.get("/api/settings/theme").json()
    assert public["siteName"] == "My Site"
    assert public["footerText"] == "Custom footer"


def test_update_settings_validation(api):
    client, headers = api
    # Empty label rejected
    response = client.put(
        "/api/settings/theme",
        headers=headers,
        json={"socialLinks": [{"label": "", "url": "https://x.com"}]},
    )
    assert response.status_code == 422
    # Missing url rejected
    response = client.put(
        "/api/settings/theme",
        headers=headers,
        json={"socialLinks": [{"label": "X"}]},
    )
    assert response.status_code == 422


def test_update_settings_requires_admin(api):
    client, _ = api
    response = client.put("/api/settings/theme", json={"siteName": "X"})
    assert response.status_code in (401, 403)


def test_overrides_fall_back_to_manifest_defaults(api):
    client, headers = api
    # Without overrides the footerText is the theme.json default
    assert client.get("/api/settings/theme").json()["footerText"] == "© 2025 MDHAPS CMS"
    client.put("/api/settings/theme", headers=headers, json={"footerText": "Overridden"})
    assert client.get("/api/settings/theme").json()["footerText"] == "Overridden"
