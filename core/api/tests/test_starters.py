"""Guarded demo removal must not cascade over an editor's work."""

from tests.test_content_types import create_type
from tests.test_i18n import create_locale
from tests.test_permissions import as_user, create_role

REMOVE = "/api/starters/remove-demo"
PAGE = "/api/content/landing/home"
TRANSLATIONS = "/api/i18n/content/landing/home/translations"


def seed(client, admin, starter="agency"):
    create_type(
        client,
        admin,
        {
            "name": "landing",
            "label": "Pages",
            "fields": [{"name": "title", "type": "text", "label": "Title"}],
        },
    )
    create_locale(client, admin)
    source = client.post(
        "/api/content/landing",
        headers=admin,
        json={
            "fields": {"title": "Welcome"},
            "slug": "home",
            "status": "published",
            "meta": {"mdhaps_starter": starter} if starter else {},
        },
    )
    assert source.status_code == 201, source.text
    translation = client.post(
        TRANSLATIONS,
        headers=admin,
        json={
            "locale_code": "ru",
            "fields": {"title": "Добро пожаловать"},
            "status": "published",
        },
    )
    assert translation.status_code == 201, translation.text
    return {
        "kind": "landing",
        "starter": "agency",
        "slug": "home",
        "id": source.json()["id"],
        "translations": [translation.json()["id"]],
    }


def test_demo_removal_checks_permission_and_exact_receipt(api):
    client, admin = api
    receipt = seed(client, admin)
    role = create_role(client, admin, "Translator", ["translations:delete"])
    _, translator = as_user(client, admin, "luna", role)
    assert client.post(REMOVE, headers=translator, json=receipt).status_code == 403
    assert client.post(REMOVE, json=receipt).status_code == 401
    for mismatch in [
        {"starter": "journal"},
        {"slug": "about"},
        {"translations": []},
        {"translations": ["old-translation"]},
        {"kind": "article"},
    ]:
        result = client.post(REMOVE, headers=admin, json={**receipt, **mismatch})
        assert result.status_code == 409 and result.json()["detail"]["code"] == "demo_changed"
    assert client.get(PAGE).status_code == 200
    assert client.post(REMOVE, headers=admin, json=receipt).status_code == 204
    assert client.get(PAGE, headers=admin).status_code == 404
    assert client.post(REMOVE, headers=admin, json=receipt).status_code == 404


def test_non_demo_source_protected_even_with_matching_ids(api):
    client, admin = api
    receipt = seed(client, admin, None)
    assert client.post(REMOVE, headers=admin, json=receipt).status_code == 409
    assert client.get(PAGE).status_code == 200


def test_source_change_protected(api):
    client, admin = api
    receipt = seed(client, admin)
    result = client.put(PAGE, headers=admin, json={"fields": {"title": "Company"}})
    assert result.status_code == 200, result.text
    assert client.post(REMOVE, headers=admin, json=receipt).status_code == 409
    assert client.get(PAGE, headers=admin).json()["fields"]["title"] == "Company"


def test_translation_change_protected_even_without_source_change(api):
    client, admin = api
    receipt = seed(client, admin)
    result = client.put(
        f"{TRANSLATIONS}/ru",
        headers=admin,
        json={"fields": {"title": "Новая редакция"}, "status": "draft"},
    )
    assert result.status_code == 200, result.text
    assert client.get(PAGE).json()["version"] == 1
    assert client.post(REMOVE, headers=admin, json=receipt).status_code == 409
    assert (
        client.get(f"{TRANSLATIONS}/ru", headers=admin).json()["fields"]["title"]
        == "Новая редакция"
    )


def test_unpublished_editorial_revision_protects_unchanged_publication(api):
    client, admin = api
    receipt = seed(client, admin)
    workflow = "/api/editorial/landing/home"
    draft = client.post(
        workflow,
        headers=admin,
        json={
            "action": "save",
            "base_version": 1,
            "expected_id": None,
            "expected_lock": None,
            "fields": {"title": "New proposal"},
        },
    )
    assert draft.status_code == 200, draft.text
    assert client.get(PAGE).json()["version"] == 1
    assert client.post(REMOVE, headers=admin, json=receipt).status_code == 409
    assert client.get(workflow, headers=admin).json()["latest"]["id"] == draft.json()["id"]


def test_replaced_translation_at_the_same_version_protected(api):
    client, admin = api
    receipt = seed(client, admin)
    locale = f"{TRANSLATIONS}/ru"
    assert client.delete(locale, headers=admin).status_code == 204
    replacement = client.post(
        TRANSLATIONS,
        headers=admin,
        json={
            "locale_code": "ru",
            "fields": {"title": "Сайт компании"},
            "status": "published",
        },
    )
    assert replacement.status_code == 201, replacement.text
    assert replacement.json()["version"] == 1
    assert client.post(REMOVE, headers=admin, json=receipt).status_code == 409
    assert client.get(locale).json()["id"] == replacement.json()["id"]
