"""Picking localized relation slugs and checking effects before deleting an entry."""

from tests.test_content_types import create_type
from tests.test_editorial import act
from tests.test_forms import create, definition, field
from tests.test_i18n import create_locale, create_post, create_translation
from tests.test_permissions import as_user, create_role

OPTIONS = "/api/relations/options"
IMPACT = "/api/site-audit/impact/"


def service(api, slug="house", title="Дом", status="published"):
    client, admin = api
    if slug == "house":
        create_type(
            client,
            admin,
            {
                "name": "service",
                "label": "Service",
                "fields": [{"name": "title", "label": "Title", "type": "text"}],
            },
        )
    response = client.post(
        "/api/content/service",
        headers=admin,
        json={"slug": slug, "status": status, "fields": {"title": title}},
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def title_in(api, slug, locale, title, status="published"):
    client, admin = api
    response = client.post(
        "/api/i18n/content/service/" + slug + "/translations",
        headers=admin,
        json={"locale_code": locale, "fields": {"title": title}, "status": status},
    )
    assert response.status_code == 201, response.text


def test_relation_search_is_localized_typed_literal_paged_and_private(api):
    client, admin = api
    assert client.get(OPTIONS).status_code == 401
    _, limited = as_user(
        client, admin, "limited", create_role(client, admin, "desk", ["media:read"])
    )
    assert client.get(OPTIONS, headers=limited).status_code == 403
    create_locale(client, admin, "fr", "French", "Français")
    service(api)
    title_in(api, "house", "fr", "Étude 20%")
    service(api, "loft", "ПРОЕКТ", "draft")
    service(api, "tower", "Дом")
    title_in(api, "tower", "fr", "Confidentiel", "draft")
    create_post(client, admin, "house", fields={"title": "Étude 20%", "body": "No excerpt"})

    def search(**params):
        response = client.get(
            OPTIONS,
            headers=admin,
            params={
                k: v
                for k, v in {"content_type": "service", "locale": "fr", **params}.items()
                if v is not None
            },
        )
        assert response.status_code == 200
        assert "no-store" in response.headers["cache-control"]
        assert "No excerpt" not in response.text
        return response.json()

    assert search(q="étude")["items"] == [
        {"type": "service", "slug": "house", "title": "Étude 20%", "status": "published"}
    ]
    assert len(search(q="Étude", content_type=None)["items"]) == 2
    assert [row["slug"] for row in search(q="дом")["items"]] == ["house", "tower"]
    assert [row["slug"] for row in search(q="%")["items"]] == ["house"]
    assert search(q="_")["items"] == search(q="Confidentiel")["items"] == []
    assert search(q="проект")["items"][0]["status"] == "draft"
    assert search(q="hous", locale="de")["items"][0]["title"] == "Дом"
    assert search(limit=2)["has_more"] is True
    assert search(limit=2, page=2) == {
        "items": [{"type": "service", "slug": "tower", "title": "Дом", "status": "published"}],
        "has_more": False,
    }
    for params in (
        {"limit": 51},
        {"page": 0},
        {"locale": "\0"},
        {"q": "\0"},
        {"content_type": "\0"},
    ):
        assert client.get(OPTIONS, headers=admin, params=params).status_code == 422


def test_deletion_reports_forms_translations_and_typed_array_references(api):
    client, admin = api
    create_locale(client, admin)
    create_locale(client, admin, "fr", "French", "Français")
    uid = service(api)
    title_in(api, "house", "ru", "Дом")
    title_in(api, "house", "fr", "Projet", "draft")
    create_type(
        client,
        admin,
        {
            "name": "catalog",
            "label": "Catalog",
            "fields": [
                {
                    "name": "services",
                    "type": "array",
                    "label": "Services",
                    "item": {"type": "relation", "relation_type": "service"},
                }
            ],
        },
    )
    response = client.post(
        "/api/content/catalog",
        headers=admin,
        json={
            "slug": "selected",
            "status": "published",
            "fields": {"services": ["house"]},
        },
    )
    assert response.status_code == 201, response.text
    create(api, definition(field("svc", "service"), field("svc2", "service", required=False)))
    create(api, definition(field("svc", "service", required=False), slug="other"))
    create(api, definition(field("svc", "service"), slug="secret", published=False))
    create(api, definition(slug="contact"))
    _, editor = as_user(
        client, admin, "editor", create_role(client, admin, "desk", ["content:delete"])
    )

    def impact():
        result = client.get(IMPACT + uid, headers=editor)
        assert result.status_code == 200, result.text
        assert "secret" not in result.text and "svc2" not in result.text
        return result.json()

    graph = impact()
    assert graph["affected_total"] == 1
    assert graph["affected"][0]["references"][0]["path"] == "services[0]"
    effects = graph["deletion"]
    assert effects["translations"] == [
        {"locale": "fr", "status": "draft"},
        {"locale": "ru", "status": "published"},
    ]
    assert effects["forms_total"] == 2 and effects["blocked_total"] == 1
    assert [(f["slug"], f["blocked"]) for f in effects["forms"]] == [
        ("consultation", True),
        ("other", False),
    ]
    assert client.get(IMPACT + uid + "?forms_page=0", headers=admin).status_code == 422
    assert (
        client.get(IMPACT + uid + "?forms_page=2", headers=admin).json()["deletion"]["forms"] == []
    )
    service(api, "loft", "Лофт")
    assert impact()["deletion"]["blocked_total"] == 0
    assert client.post("/api/content/service/house/unpublish", headers=admin).status_code == 200
    assert impact()["deletion"]["forms_total"] == 0


def test_translated_and_private_references_are_reported_per_editor(api):
    client, admin = api
    create_locale(client, admin)
    target = create_post(client, admin, "target")
    create_post(client, admin)
    create_translation(
        client,
        admin,
        "hello",
        "ru",
        fields={"title": "Текст", "body": '<a href="/blog/target">Текст</a>'},
    )
    act(
        client, admin, "save", fields={"title": "Working", "body": '<a href="/blog/target">See</a>'}
    )
    _, reader = as_user(
        client, admin, "reader", create_role(client, admin, "desk", ["content:read"])
    )
    for headers, visible in ((admin, True), (reader, False)):
        response = client.get(IMPACT + target["id"], headers=headers)
        row = response.json()["affected"][0]
        assert row["locales"] == ["ru"]
        assert row["working_copy"] is visible
