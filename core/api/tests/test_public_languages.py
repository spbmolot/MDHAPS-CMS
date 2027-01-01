"""Only published translations of visible sources belong in public SEO links."""

from tests.test_i18n import create_locale, create_post, create_translation


def test_live_translation_codes_follow_publication_and_active_languages(api):
    client, headers = api
    create_locale(client, headers, "en", "English", "English", is_default=True)
    create_locale(client, headers, "ru")
    create_locale(client, headers, "fr", "French", "Français")
    create_post(client, headers)
    url = "/api/content/post/hello"

    def languages():
        response = client.get(url)
        assert response.status_code == 200
        return response.json()["published_locales"]

    assert languages() == []
    create_translation(client, headers, "hello", "fr", "draft")
    create_translation(client, headers, "hello", "ru", "published")
    assert languages() == ["ru"]
    for active in (False, True):
        response = client.put(
            "/api/i18n/locales/ru", headers=headers, json={"is_active": active}
        )
        assert response.status_code == 200
        assert languages() == (["ru"] if active else [])
    assert client.delete(
        "/api/i18n/content/post/hello/translations/ru", headers=headers
    ).status_code == 204
    assert languages() == []


def test_detail_includes_only_the_requested_live_translation(api):
    client, headers = api
    create_locale(client, headers, "en", "English", "English", is_default=True)
    create_locale(client, headers, "ru")
    create_locale(client, headers, "fr", "French", "Français")
    create_locale(client, headers, "de", "German", "Deutsch")
    create_post(client, headers)
    create_translation(client, headers, "hello", "ru", "published")
    create_translation(client, headers, "hello", "fr", "published", {"title": "Salut"})
    create_translation(client, headers, "hello", "de", "draft", {"title": "Private"})
    url = "/api/content/post/hello"

    original = client.get(url).json()
    assert original["published_locales"] == ["fr", "ru"]
    assert "published_translation" not in original
    for code in ("ru", "fr"):
        live = client.get(f"/api/i18n/content/post/hello/translations/{code}").json()
        detail = client.get(url, params={"include_translation": code}).json()
        assert detail.pop("published_translation") == {
            key: live[key] for key in ("locale_code", "status", "fields", "meta")
        }
        assert detail == original
    for code in ("en", "de", "it"):
        for auth in ({}, headers):
            result = client.get(url, headers=auth, params={"include_translation": code})
            assert result.status_code == 200
            assert result.json() == original
    assert client.get(url, params={"include_translation": "ru/invalid"}).status_code == 422
    assert client.put(
        "/api/i18n/locales/ru", headers=headers, json={"is_active": False}
    ).status_code == 200
    detail = client.get(url, params={"include_translation": "ru"}).json()
    assert detail["published_locales"] == ["fr"]
    assert "published_translation" not in detail


def test_drafts_and_previews_never_inline_a_translation(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers, status="draft")
    create_translation(client, headers, "hello", "ru", "published")
    url = "/api/content/post/hello"
    query = {"include_translation": "ru"}
    assert client.get(url, params=query).status_code == 404
    draft = client.get(url, params=query, headers=headers).json()
    assert draft["published_locales"] == []
    assert "published_translation" not in draft
    assert client.post(url + "/publish", headers=headers).status_code == 200
    token = client.post(url + "/preview-token", headers=headers)
    assert token.status_code == 200
    preview = client.get(
        url, params={**query, "draft_token": token.json()["preview_token"], "require_preview": True}
    )
    assert preview.status_code == 200
    assert {"private", "no-store"} <= set(preview.headers["cache-control"].split(", "))
    assert preview.json()["published_locales"] == []
    assert "published_translation" not in preview.json()
    assert client.get(url, params=query).json()["published_translation"]["locale_code"] == "ru"
    query["draft_token"] = "invalid"
    detail = client.get(url, params=query).json()
    assert detail["published_locales"] == []
    assert "published_translation" not in detail
    assert client.get(url, params={**query, "require_preview": True}).status_code == 404


def test_locale_configuration_invalidates_cached_language_links(api, monkeypatch):
    from app.core import revalidation
    from tests.test_sync_jobs import configure_theme

    client, headers = api
    configure_theme(monkeypatch)
    tags = []

    async def accept(tag):
        tags.append(tag)
        return True

    monkeypatch.setattr(revalidation, "revalidate_tag", accept)
    create_locale(client, headers, "en", "English", "English", is_default=True)
    create_locale(client, headers, "ru")
    assert tags == ["content", "content"]
    for code, data in [
        ("ru", {"is_default": True}),
        ("en", {"is_active": False}),
        ("en", {"is_active": True}),
    ]:
        tags.clear()
        response = client.put("/api/i18n/locales/" + code, headers=headers, json=data)
        assert response.status_code == 200
        assert tags == ["content"]
    tags.clear()
    assert client.delete("/api/i18n/locales/en", headers=headers).status_code == 204
    assert tags == ["content"]


def test_public_translation_uses_the_requested_post_and_active_locale(api):
    client, headers = api
    create_locale(client, headers, "en", "English", "English", is_default=True)
    create_locale(client, headers, "ru")
    create_locale(client, headers, "fr", "French", "Français")
    create_post(client, headers, slug="one")
    create_post(client, headers, slug="two")
    create_translation(client, headers, "one", "ru", "published", {"title": "First"})
    create_translation(client, headers, "one", "fr", "draft", {"title": "Private"})
    create_translation(client, headers, "two", "fr", "published", {"title": "Second"})

    def read(slug, language):
        return client.get(f"/api/i18n/content/post/{slug}/translations/{language}")

    for slug, language in [("one", "fr"), ("two", "ru"), ("one", "es"), ("missing", "fr")]:
        assert read(slug, language).status_code == 404
    assert read("one", "ru").json()["fields"]["title"] == "First"
    assert read("two", "fr").json()["fields"]["title"] == "Second"
    assert client.put("/api/i18n/locales/ru", headers=headers, json={"is_active": False}).status_code == 200
    assert read("one", "ru").status_code == 404
    assert read("two", "fr").json()["fields"]["title"] == "Second"
