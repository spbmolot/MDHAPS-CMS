"""Preflight must reject the candidate before changing any settings or plugin records."""

import json
from pathlib import Path

import pytest

from app import __version__
from app.config import get_settings
from app.services.extension_contract import (
    PLUGIN_API_VERSION,
    SDK_VERSION,
    contract_version,
    satisfies,
    validate_requirements,
)
from tests.test_api_keys import auth_key, create_key

ROOT = Path(__file__).resolve().parents[3]
RANGES = ROOT / "tests/compatibility/extension-ranges.json"


def test_api_reports_versions_from_the_same_release():
    for package, version in (
        ("package.json", __version__),
        ("packages/sdk/package.json", SDK_VERSION),
        ("packages/plugin-api/package.json", PLUGIN_API_VERSION),
    ):
        assert json.loads((ROOT / package).read_text("utf-8"))["version"] == version


@pytest.mark.parametrize("case", json.loads(RANGES.read_text("utf-8")))
def test_version_ranges_match_plugin_host(case):
    actual, requirement, expected, *component = case
    target = contract_version(component[0], actual) if component else actual
    assert satisfies(target, requirement) is expected


@pytest.mark.parametrize("version", ["1.8.0", "1.9.0", "2.0.0-beta.1", "2.0.0-beta.2", "2.0.0-beta.3", "2.0.0-rc.1", "2.0.0"])
def test_bundled_manifests_cover_upgrade_sources_and_target(version):
    base = {"cms": version, "api": version}
    for name in ("default", "studio"):
        folder = ROOT / "themes" / name
        manifest = json.loads((folder / "theme.json").read_text("utf-8"))
        assert (
            manifest["version"]
            == json.loads((folder / "package.json").read_text("utf-8"))["version"]
        )
        validate_requirements("theme", manifest, {**base, "sdk": SDK_VERSION})
    plugin = ROOT / "examples/plugins/reading-time/plugin.json"
    validate_requirements(
        "plugin", json.loads(plugin.read_text("utf-8")), {**base, "pluginApi": PLUGIN_API_VERSION}
    )


def test_theme_preflight_is_read_only_and_accepts_content_reader(api, monkeypatch, tmp_path):
    client, admin = api
    settings = get_settings()
    monkeypatch.setattr(settings, "config_dir", tmp_path)
    reader = auth_key(create_key(client, admin, ["read:content"])["key"])
    url = "/api/themes/check-compatibility"
    assert client.post(url, json={}).status_code in (401, 403)
    assert (
        client.post("/api/plugins/check-compatibility", headers=reader, json={}).status_code == 403
    )
    for name in ("default", "studio"):
        candidate = json.loads((ROOT / "themes" / name / "theme.json").read_text("utf-8"))
        response = client.post(url, headers=reader, json=candidate)
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["compatible"] is True
        assert result["versions"] == {
            "cms": __version__,
            "api": settings.api_version,
            "sdk": "1.0.0",
        }
        assert set(candidate["requires"]["capabilities"]) <= set(result["capabilities"])
    for candidate in ({}, {"requires": {"mdhaps": ">=1.0.0"}}, {"mdhapsVersion": "^2.0.0"}):
        assert client.post(url, headers=reader, json=candidate).status_code == 200
    assert not (tmp_path / "theme-settings.json").exists()


def test_incompatible_theme_never_replaces_settings(api, monkeypatch, tmp_path):
    client, admin = api
    monkeypatch.setenv("THEMES_DIR", str(tmp_path))
    monkeypatch.setattr(get_settings(), "config_dir", tmp_path)
    path = tmp_path / "theme-settings.json"
    previous = b'{"active":"old","overrides":{"siteName":"Existing site"}}'
    path.write_bytes(previous)
    theme = tmp_path / "candidate"
    theme.mkdir()
    for extra in (
        {"requires": {"cms": "<2.0.0"}},
        {"requires": {"cms": ">=2.1.0"}},
        {"requires": {"api": "^1.8.0"}},
        {"requires": {"api": "<1.0.0"}},
        {"requires": {"sdk": ">=2.0.0"}},
        {"requires": {"pluginApi": "^1.0.0"}},
        {"requires": {"cms": "^1.0.0", "mdhaps": "<1.0.0"}},
        {"requires": {"capabilities": ["content", "missing"]}},
        {"requires": {"capabilities": [{}]}},
        {"requires": {"capabilities": "content"}},
        {"requires": []},
        {"requires": None},
        {"mdhapsVersion": "<2.0.0"},
        {"mdhapsVersion": ">=2.1.0"},
    ):
        candidate = {"name": "Test", "version": "1.0.0", **extra}
        (theme / "theme.json").write_text(json.dumps(candidate), encoding="utf-8")
        preflight = client.post("/api/themes/check-compatibility", headers=admin, json=candidate)
        assert preflight.status_code == 409
        assert preflight.json()["detail"]["code"] == "extension_incompatible"
        for dry_run in ("true", "false"):
            response = client.put(
                "/api/themes/active",
                params={"dry_run": dry_run},
                headers=admin,
                json={"name": "candidate"},
            )
            assert response.status_code == 409, response.text
            assert response.json() == preflight.json()
            assert path.read_bytes() == previous
    assert client.get("/api/themes", headers=admin).status_code == 200
    path.write_text('{"active":"candidate"}', encoding="utf-8")
    assert client.get("/api/themes/blocks", headers=admin).status_code == 409
