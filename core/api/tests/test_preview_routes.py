"""Preview paths and the localized catalogue rendered by Studio."""

import json

from app.config import get_settings
from app.services.themes import preview_routes
from tests.test_content_types import create_type
from tests.test_editorial import body
from tests.test_i18n import create_locale
from tests.test_preview import create_content, preview_token
from tests.test_studio_shared import STUDIO

ROUTES = "/api/themes/preview-routes"


def test_routes_use_only_active_theme_and_local_templates(api, monkeypatch, tmp_path):
    client, admin = api
    assert client.get(ROUTES).status_code == 401
    assert client.get(ROUTES, headers=admin).json()["post"] == "/[locale]/blog/[slug]"
    monkeypatch.setattr(get_settings(), "config_dir", tmp_path)
    (tmp_path / "theme-settings.json").write_text('{"active":"studio"}')
    routes = client.get(ROUTES, headers=admin).json()
    assert "post" not in routes
    assert routes["service"] == "/services/[slug]?lang=[locale]"
    assert routes["specialist"] == "/specialists/[slug]?lang=[locale]"
    custom = tmp_path / "gallery"
    custom.mkdir()
    paths = {
        "exhibit": "/[locale]/museum/exhibits/[slug]",
        "news": "/news/[slug]",
        "scheme": "https://example.org/[slug]",
        "domain": "//example/[slug]",
        "relative": "/foo/../[slug]",
        "redirect": "/[slug]?next=/home",
        "duplicate": "/[locale]/[slug]?lang=[locale]",
        "escape": "/%2e%2e/[slug]",
        "internal": "/[locale]/api/content/[slug]",
        "unknown": "/[id]",
        "invalid": ["not a string"],
    }
    (custom / "theme.json").write_text(json.dumps({"previewRoutes": paths}))
    monkeypatch.setenv("THEMES_DIR", str(tmp_path))
    (tmp_path / "theme-settings.json").write_text('{"active":"gallery"}')
    assert client.get(ROUTES, headers=admin).json() == {
        "exhibit": paths["exhibit"],
        "news": paths["news"],
    }
    assert preview_routes({"previewRoutes": None}) == {}
    assert preview_routes(None) == {}


def test_preview_links_cannot_follow_a_reused_slug(api):
    client, admin = api
    create_content(client, admin)
    token = preview_token(client, admin)
    url = "/api/content/post/draft-page"
    assert client.delete(url, headers=admin).is_success
    create_content(client, admin)
    assert client.get(url, params={"draft_token": token}).status_code == 404
    query = '{ post(slug: "draft-page", draftToken: "%s") { slug } }' % token
    assert client.post("/api/graphql", json={"query": query}).json()["data"]["post"] is None


def test_studio_preview_uses_revision_translation_and_its_own_duration(api):
    client, admin = api
    schema = json.loads((STUDIO / "site.json").read_text("utf8"))["types"]["service"]
    create_type(client, admin, {"name": "service", **schema})
    create_locale(client, admin, "fr", "French", "Français")
    fields = {"title": "House", "summary": "Design", "specialist": "vera", "minimum_weeks": 12}
    create_content(client, admin, "house", "service", "published", fields)
    translation = client.post(
        "/api/i18n/content/service/house/translations",
        headers=admin,
        json={
            "locale_code": "fr",
            "status": "published",
            "fields": {"title": "Maison", "summary": "Projet"},
        },
    )
    assert translation.status_code == 201, translation.text
    path = "/api/editorial/service/house"
    live = "/api/content/service/house"

    def save(**data):
        view = client.get(path, headers=admin).json()
        assert view["live_published"] and view["languages"]["fr"]["published"]
        r = client.post(path, headers=admin, json=body(view, "save", **data))
        assert r.status_code == 200, r.text
        result = client.post(path + "/" + r.json()["id"] + "/preview", headers=admin)
        assert result.status_code == 200
        return result.json()["preview_token"]

    def read(*, preview=None):
        params = {"studio_locale": "fr"}
        if preview:
            params.update(draft_token=preview, require_preview="true")
        return client.get(live, params=params).json()["fields"]

    source = save(fields={**fields, "minimum_weeks": 16})
    assert read(preview=source)["title"] == "Maison"
    assert read(preview=source)["duration"] == "À partir de 16 semaines"
    token = save(
        locale="fr",
        fields={"title": "Maison sur mesure", "summary": "Projet"},
        translation_id=translation.json()["id"],
        translation_version=1,
    )
    assert read(preview=token)["title"] == "Maison sur mesure"
    assert read(preview=token)["duration"] == "À partir de 16 semaines"
    assert read()["title"] == "Maison"
    assert read()["duration"] == "À partir de 12 semaines"
    assert (
        client.get(live, params={"draft_token": "bad", "require_preview": "true"}).status_code
        == 404
    )
    assert client.get(live, params={"draft_token": "bad"}).status_code == 200


def test_studio_preview_handles_unpublished_translation_without_publishing(api):
    client, admin = api
    schema = json.loads((STUDIO / "site.json").read_text("utf8"))["types"]["service"]
    create_type(client, admin, {"name": "service", **schema})
    create_locale(client, admin, "fr", "French", "Français")
    fields = {"title": "Villa", "summary": "Design", "specialist": "vera", "minimum_weeks": 12}
    create_content(client, admin, "villa", "service", "draft", fields)
    translation = client.post(
        "/api/i18n/content/service/villa/translations",
        headers=admin,
        json={"locale_code": "fr", "status": "draft", "fields": {"title": "Villa privée"}},
    )
    assert translation.status_code == 201
    live = "/api/content/service/villa"
    token = preview_token(client, admin, "villa", "service")
    result = client.get(live, params={"draft_token": token, "studio_locale": "fr"})
    assert result.headers["cache-control"] == "private, no-store"
    response = result.json()
    assert response["fields"]["title"] == "Villa privée"
    assert response["fields"]["duration"] == "À partir de 12 semaines"
    assert client.get(live, params={"studio_locale": "fr"}).status_code == 404
