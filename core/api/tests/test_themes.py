"""Theme discovery and theme settings API."""

import asyncio
import json

import pytest

from app.config import get_settings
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
    from app.api import themes

    client, _ = api
    original = themes.load_theme_settings
    reads = []

    def check_io(settings):
        with pytest.raises(RuntimeError, match="no running event loop"):
            asyncio.get_running_loop()
        reads.append(True)
        return original(settings)

    monkeypatch.setattr(themes, "load_theme_settings", check_io)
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
