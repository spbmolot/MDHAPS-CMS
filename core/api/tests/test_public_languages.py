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
