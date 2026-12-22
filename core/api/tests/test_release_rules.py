"""REST writes and portable-site preflight must enforce the same release rules."""

from datetime import UTC, datetime

import httpx
import pytest
from fastapi import HTTPException

from app.config import get_settings
from scripts.site_bundle import import_site
from tests import test_reuse

studio = test_reuse.studio
START = "2070-01-01T11:00:00+03:00"
END = "2070-01-01T09:00:00Z"


def test_preflight_matches_page_create_and_partial_update(studio):
    client, profile, content = studio
    import_site(client, profile, apply=True)
    page = dict(content[-1], status="draft", slug="ru")
    url = "/api/content/page"

    # The locale is reserved on release, but the draft can be saved first.
    assert import_site(client, profile, content=[page])["new_entries"] == 1
    for patch, status in [
        ({"status": "published"}, 409),
        ({"publish_at": START}, 409),
        ({"publish_at": START, "unpublish_at": "2070-01-01T08:00:00Z"}, 422),
    ]:
        candidate = {**page, **patch}
        with pytest.raises(HTTPException) as error:
            import_site(client, profile, content=[candidate])
        response = client.post(url, json=candidate)
        assert error.value.status_code == response.status_code == status
        assert error.value.detail == response.json()["detail"]

    assert client.post(url, json=page).status_code == 201
    assert client.put(url + "/ru", json={"publish_at": START}).status_code == 409
    assert client.get(url + "/ru").json()["publish_at"] is None
    queued = client.put(
        url + "/ru", json={"slug": "home", "publish_at": START, "unpublish_at": END}
    )
    assert queued.status_code == 200
    assert datetime.fromisoformat(queued.json()["publish_at"]) == datetime(
        2070, 1, 1, 8, tzinfo=UTC
    )
    # With no new status or schedule supplied, the pending publication still matters.
    assert client.put(url + "/home", json={"slug": "ru"}).status_code == 409
    published = client.put(url + "/home", json={"status": "published"})
    assert published.status_code == 200
    assert published.json()["publish_at"] is None
    assert datetime.fromisoformat(published.json()["unpublish_at"]) == datetime.fromisoformat(END)


def test_section_schema_and_nested_errors_match_preflight(studio):
    client, profile, _ = studio
    section = profile["sections"][0]
    blocks = profile["types"]["page"]["fields"].pop()
    with pytest.raises(HTTPException) as missing:
        import_site(client, profile)
    response = client.post("/api/sections", json=section)
    assert missing.value.status_code == response.status_code == 409
    assert missing.value.detail == response.json()["detail"]

    profile["types"]["page"]["fields"].append(blocks)
    assert client.post("/api/content-types/import", json=profile["types"]).is_success
    del section["block"]["title"]
    with pytest.raises(HTTPException) as invalid:
        import_site(client, profile)
    response = client.post("/api/sections", json=section)
    assert invalid.value.status_code == response.status_code == 422
    assert invalid.value.detail == response.json()["detail"]
    assert invalid.value.detail[0]["field"] == "blocks.0.title"
    assert client.get("/api/sections").json() == []


def test_section_defaults_are_identical_on_import_and_reuse(studio):
    client, profile, _ = studio
    block_types = profile["types"]["page"]["fields"][1]["block_types"]
    grid = next(kind for kind in block_types if kind["name"] == "service_grid")
    grid["children"].append(
        {"name": "compact", "type": "boolean", "label": "Compact", "default": False}
    )
    section = profile["sections"][0]
    section["name"] = "  Services  "
    assert import_site(client, profile)["new_sections"] == 1
    assert client.get("/api/sections").json() == []
    assert import_site(client, profile, apply=True)["new_sections"] == 1
    (saved,) = client.get("/api/sections").json()
    assert saved["valid"] and saved["name"] == "Services"
    assert saved["block"] == {**section["block"], "compact": False}
    assert import_site(client, profile)["new_sections"] == 0


def test_deployment_check_blocks_preflight_and_scheduled_creation(studio, monkeypatch):
    client, profile, content = studio
    import_site(client, profile, apply=True)
    page = dict(content[-1], status="draft", publish_at=START)
    settings = get_settings()
    monkeypatch.setattr(settings, "theme_runtime_url", "http://theme.invalid/api/theme-runtime")

    async def offline(self, url):
        assert url == settings.theme_runtime_url
        raise httpx.ReadTimeout("offline")

    monkeypatch.setattr(httpx.AsyncClient, "get", offline)
    with pytest.raises(ValueError, match="503"):
        import_site(client, profile, content=[page])
    assert client.post("/api/content/page", json=page).status_code == 503
    assert client.get("/api/content/page/home").status_code == 404
