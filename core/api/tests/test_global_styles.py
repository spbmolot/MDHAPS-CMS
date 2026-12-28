"""Theme-specific public styles and optimistic writes from the editor."""

import json
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from pydantic import ValidationError

from app.api import themes
from app.config import get_settings
from app.schemas.site_profile import ThemeSettingsUpdate
from app.services.themes import edit_theme_settings
from scripts.site_bundle import export_site, import_site
from tests import test_reuse
from tests.test_permissions import as_user, create_role

studio = test_reuse.studio
Api = tuple[TestClient, dict[str, str]]
URL = "/api/settings/theme"
STYLES = {
    "background": "#FEfeFE",
    "color": "#000000",
    "accent": "#136B29",
    "font": "sans",
    "headingFont": "mono",
    "size": 24,
    "headingSize": 96,
    "radius": 0,
    "gap": 96,
    "maxWidth": 760,
}


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "config_dir", tmp_path)


@pytest.mark.parametrize(
    "styles",
    [
        None,
        [],
        {"css": "display:none"},
        {"accent": "#fff"},
        {"background": "#112233;background:url(/a)"},
        {"color": "transparent"},
        {"font": "url(/test)"},
        {"headingFont": "system-ui"},
        {"size": 11},
        {"size": 25},
        {"size": "18"},
        {"headingSize": 23},
        {"headingSize": 97},
        {"radius": True},
        {"radius": 49},
        {"gap": -1},
        {"gap": 97},
        {"maxWidth": 759},
        {"maxWidth": 1681},
        {"maxWidth": 1100.5},
    ],
)
def test_style_allowlist_for_profiles_and_api(styles: object) -> None:
    with pytest.raises(ValidationError):
        ThemeSettingsUpdate.model_validate({"globalStyles": styles})


def test_replace_reset_preserve_other_settings_and_detect_stale_tabs(
    api: Api, monkeypatch: pytest.MonkeyPatch
) -> None:
    client, headers = api
    refresh = AsyncMock()
    monkeypatch.setattr(themes, "revalidate_all", refresh)

    def put(**values: object) -> Response:
        return client.put(URL, headers=headers, json=values)

    first = client.get(URL)
    assert first.headers["Cache-Control"] == "no-cache"
    assert first.json()["globalStyles"] == {}
    assert put(expectedTheme="default", expectedGlobalStyles={}, globalStyles=STYLES).is_success
    refresh.assert_awaited_once()
    assert put(footerText="Updated separately").json()["globalStyles"] == STYLES
    assert put(globalStyles={"size": 18}, expectedGlobalStyles={}).status_code == 409
    assert put(globalStyles={"size": 0}).status_code == 422
    assert put(globalStyles={"color": "#fff", "gap": True}).status_code == 422
    assert put(globalStyles=None).status_code == 422
    assert refresh.await_count == 2
    assert client.get(URL).json()["globalStyles"] == STYLES
    saved = put(globalStyles={"font": "serif"}, expectedGlobalStyles=STYLES).json()
    assert saved["globalStyles"] == {"font": "serif"}
    assert saved["footerText"] == "Updated separately"
    assert "expectedGlobalStyles" not in saved
    assert put(globalStyles={}).is_success
    assert client.get(URL).json()["globalStyles"] == {}


def test_style_permissions_do_not_grant_menu_or_theme_management(api: Api) -> None:
    client, admin = api
    role = create_role(client, admin, "stylist", ["settings:manage"])
    _, stylist = as_user(client, admin, "stylist", role)
    role = create_role(client, admin, "theme-owner", ["themes:manage"])
    _, owner = as_user(client, admin, "theme-owner", role)
    styles = {"globalStyles": STYLES}
    assert client.put(URL, json=styles).status_code in {401, 403}
    assert client.put(URL, headers=owner, json=styles).status_code == 403
    assert client.put(URL, headers=stylist, json=styles).is_success
    assert client.put(URL, headers=stylist, json={**styles, "menus": {}}).status_code == 403
    assert client.put(URL, headers=owner, json={"siteName": "Updated"}).is_success
    assert client.get(URL).json()["globalStyles"] == STYLES


def test_bad_settings_files_do_not_leak_or_overwrite_existing_settings(
    api: Api, tmp_path: Path
) -> None:
    client, headers = api
    path = tmp_path / "theme-settings.json"
    bad = {"globalStyles": STYLES}
    path.write_text("{broken", encoding="utf-8")
    assert client.get(URL).json()["globalStyles"] == {}
    assert client.put(URL, headers=headers, json=bad).status_code == 503
    assert path.read_text("utf-8") == "{broken"
    path.write_text(
        json.dumps({"stylesByTheme": {"default": {**STYLES, "unsafe": "private"}}}),
        encoding="utf-8",
    )
    response = client.get(URL)
    assert response.json()["globalStyles"] == {} and "private" not in response.text
    with edit_theme_settings(get_settings()):
        assert client.put(URL, headers=headers, json=bad).status_code == 409
    assert client.put(URL, headers=headers, json=bad).is_success


def test_styles_follow_the_theme_and_portable_profile(
    studio: tuple[TestClient, dict[str, Any], list[dict[str, Any]]],
) -> None:
    client, profile, _ = studio
    assert client.put(URL, json={"globalStyles": {"gap": 6}}).is_success
    profile["presentation"]["globalStyles"] = {"size": "16"}
    with pytest.raises(ValidationError):
        import_site(client, profile, apply=True)
    assert client.get(URL).json()["theme"] == "default"
    profile["presentation"]["globalStyles"] = STYLES
    import_site(client, profile, apply=True)
    assert client.put(URL, json={"globalStyles": {}, "expectedTheme": "default"}).status_code == 409
    assert export_site(client)["presentation"]["globalStyles"] == STYLES
    del profile["presentation"]["globalStyles"]
    import_site(client, profile, apply=True)
    assert client.get(URL).json()["globalStyles"] == STYLES
    assert client.put("/api/themes/active", json={"name": "default"}).is_success
    assert client.get(URL).json()["globalStyles"] == {"gap": 6}
    assert client.put("/api/themes/active", json={"name": "studio"}).is_success
    assert client.get(URL).json()["globalStyles"] == STYLES
