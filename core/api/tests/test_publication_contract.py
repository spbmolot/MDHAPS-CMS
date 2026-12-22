"""Stage 8 regression cases for public routes, lists and dependency failures."""

import asyncio
from typing import get_args
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from fastapi import HTTPException
from meilisearch.errors import MeilisearchCommunicationError, MeilisearchTimeoutError

import app.api.search as search_api
import app.core.search as search
from app.config import get_settings
from app.core.appearance import InterfaceLocale
from app.services.themes import block_support, get_active_manifest, scan_themes
from tests.test_i18n import create_locale, create_post, create_translation
from tests.test_search import create_default_locales


def page(client, headers, slug, **kwargs):
    return client.post(
        "/api/content/page",
        headers=headers,
        json={
            "slug": slug,
            "fields": {"title": "Test", "body": "Text"},
            **kwargs,
        },
    )


def test_studio_reserves_every_profile_locale(test_settings):
    studio = block_support("studio", scan_themes(test_settings)["studio"])
    assert set(studio.locales) == set(get_args(InterfaceLocale))
    for code in studio.locales:
        with pytest.raises(HTTPException) as exc:
            studio.check_page(code, {})
        assert exc.value.status_code == 409 and f"/{code}" in exc.value.detail


def test_reserved_routes_checked_on_every_release(api, monkeypatch, tmp_path):
    c, h = api
    monkeypatch.setattr(get_settings(), "config_dir", tmp_path)
    reserved = c.get("/api/themes/blocks", headers=h).json()["reservedSlugs"]
    assert {"blog", "about", "search", "api", "admin", "uploads", "ru", "en"} <= set(reserved)
    for slug in ("about", "blog", "search", "ru"):
        result = page(c, h, slug, status="published")
        assert result.status_code == 409 and slug in result.json()["detail"]
    assert page(c, h, "about", publish_at="2037-01-01T00:00:00Z").status_code == 409
    assert page(c, h, "about").status_code == 201
    url = "/api/content/page/about"
    assert c.post(url + "/publish", headers=h).status_code == 409
    assert c.get(url).status_code == 404
    assert (
        c.put(url, headers=h, json={"slug": "about-us", "status": "published"}).status_code == 200
    )
    assert c.put(url + "-us", headers=h, json={"slug": "blog"}).status_code == 409
    assert c.get(url + "-us").status_code == 200
    assert page(c, h, "apiary", status="published").status_code == 201
    # A post at /blog/about does not collide with the static page.
    create_post(c, h, slug="about")


def test_theme_switch_checks_existing_routes(api, monkeypatch, tmp_path):
    c, h = api
    monkeypatch.setattr(get_settings(), "config_dir", tmp_path)
    assert c.put("/api/themes/active", headers=h, json={"name": "studio"}).status_code == 200
    assert page(c, h, "about", status="published").status_code == 201
    for dry in ("true", "false"):
        assert (
            c.put(
                "/api/themes/active?dry_run=" + dry, headers=h, json={"name": "default"}
            ).status_code
            == 409
        )
    assert c.get("/api/settings/theme").json()["theme"] == "studio"


def test_verify_deployed_build_before_activation_and_publication(api, monkeypatch, tmp_path):
    c, h = api
    settings = get_settings()
    monkeypatch.setattr(settings, "config_dir", tmp_path)
    monkeypatch.setattr(settings, "theme_runtime_url", "http://theme.local/api/theme-runtime")
    expected = block_support(*get_active_manifest(settings)).model_dump()
    deployed = expected.copy()

    async def runtime(_self, url):
        assert url == settings.theme_runtime_url
        if not deployed:
            raise httpx.ReadTimeout("connection failed")
        return httpx.Response(200, request=httpx.Request("GET", url), json=deployed)

    monkeypatch.setattr(httpx.AsyncClient, "get", runtime)
    assert c.put("/api/themes/active", headers=h, json={"name": "studio"}).status_code == 409
    assert c.get("/api/settings/theme").json()["theme"] == "default"
    assert page(c, h, "demo").status_code == 201
    url = "/api/content/page/demo"
    for patch in ({"version": "old"}, {"locales": []}, {"pageBlocks": []}, {"reservedSlugs": []}):
        deployed = {**expected, **patch}
        assert c.post(url + "/publish", headers=h).status_code == 409
    deployed = {}
    assert c.post(url + "/publish", headers=h).status_code == 503
    assert c.get(url).status_code == 404
    deployed = expected
    assert c.post(url + "/publish", headers=h).status_code == 200


def test_listing_translations_are_public_overlays_and_do_not_modify_source(api):
    c, h = api
    create_locale(c, h)
    for slug in ("public", "missing", "private"):
        create_post(c, h, slug=slug)
    create_translation(c, h, "public", "ru", "published", {"title": "Заголовок"})
    create_translation(c, h, "private", "ru", "draft", {"title": "Секрет"})

    def listing(locale):
        response = c.get("/api/content/post", params={"locale": locale})
        assert response.status_code == 200
        assert response.json()["total"] == 3
        return {p["slug"]: p["fields"] for p in response.json()["items"]}

    original = listing("en")
    localized = listing("ru")
    assert localized["public"]["title"] == "Заголовок"
    assert localized["public"]["body"] == "Text"
    assert localized["private"] == localized["missing"] == original["public"]
    assert listing("xx") == original
    assert c.get("/api/content/post/public").json()["fields"]["title"] == "Hello"


def test_search_timeout_recovery_and_redaction(api, monkeypatch, caplog):
    c, h = api
    create_default_locales(c, h)
    create_post(c, h)
    monkeypatch.setattr(get_settings(), "search_semantic_enabled", True)
    sdk = Mock()
    monkeypatch.setattr(search_api, "setup_content_indexes", AsyncMock())
    monkeypatch.setattr(search, "_meili_client", sdk)
    single = sdk.index.return_value.search
    single.side_effect = MeilisearchTimeoutError("private upstream details")
    sdk.multi_search.side_effect = MeilisearchCommunicationError("private upstream details")
    sdk.get_indexes.side_effect = MeilisearchTimeoutError("private upstream details")
    for path in (
        "?content_type=post",
        "?content_type=post&semantic_ratio=0.5",
        "/suggest?",
        "/stats?",
    ):
        response = c.get(
            "/api/search" + path + "&q=audit-query", headers=h if "stats" in path else None
        )
        assert response.status_code == 503, response.text
        assert response.json() == {"detail": "Search service unavailable"}
    assert single.call_count == 2
    assert sdk.multi_search.called
    assert "private upstream details" not in caplog.text
    assert c.get("/api/content/post/hello").status_code == 200
    single.side_effect = None
    single.return_value = {"hits": [], "estimatedTotalHits": 0}
    assert c.get("/api/search?q=hello&content_type=post").status_code == 200


def test_end_to_end_deadline_during_index_setup(api, monkeypatch):
    c, h = api
    create_default_locales(c, h)
    create_post(c, h)
    monkeypatch.setattr(search_api, "SEARCH_DEADLINE_SECONDS", 0.02)

    async def stalled(_names):
        await asyncio.sleep(5)

    monkeypatch.setattr(search_api, "setup_content_indexes", stalled)
    assert c.get("/api/search/suggest?q=hello").status_code == 503
    assert c.get("/api/content/post/hello").status_code == 200


def test_cold_start_timeout_then_reconnect(api, monkeypatch, caplog):
    c, h = api
    create_default_locales(c, h)
    create_post(c, h)
    sdk = Mock()
    sdk.health.side_effect = [
        MeilisearchTimeoutError("private upstream details"),
        {"status": "available"},
    ]
    sdk.index.return_value.search.return_value = {"hits": [], "estimatedTotalHits": 0}
    monkeypatch.setattr(search, "_meili_client", None)
    monkeypatch.setattr(search, "_settings", get_settings())
    monkeypatch.setattr(search, "_next_attempt", 0.0)
    monkeypatch.setattr(search, "Client", Mock(return_value=sdk))
    monkeypatch.setattr(search, "setup_media_index", AsyncMock())
    monkeypatch.setattr(search_api, "setup_content_indexes", AsyncMock())
    path = "/api/search?content_type=post&q=hello"
    assert c.get(path).status_code == 503
    assert c.get(path).status_code == 503
    assert sdk.health.call_count == 1
    assert "private upstream details" not in caplog.text
    monkeypatch.setattr(search, "_next_attempt", 0.0)
    assert c.get(path).status_code == 200
    assert sdk.health.call_count == 2
