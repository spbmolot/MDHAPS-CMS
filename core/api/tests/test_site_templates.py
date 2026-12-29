"""Installing a collection is atomic, draft-only and respects active theme support."""

from typing import Any

from fastapi import HTTPException
from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from tests import test_page_builder
from tests.test_permissions import as_user, create_role

Builder = tuple[TestClient, dict[str, str], dict[str, Any]]
builder = test_page_builder.builder
BATCH = "/api/content/page/batch-drafts"
PAGES = "/api/content/page/"


def drafts(*slugs: str) -> dict[str, list[dict[str, Any]]]:
    return {
        "pages": [
            {
                "slug": slug,
                "fields": {
                    "title": slug,
                    "blocks": [
                        {"type": "hero", "title": slug},
                        {
                            "type": "container",
                            "_design": {
                                "tracks": [1, 2],
                                "tablet": {"tracks": [1]},
                                "mobile": {"tracks": [1]},
                            },
                            "blocks": [{"type": "quote", "title": "Team", "text": "Hello"}],
                        },
                    ],
                },
            }
            for slug in slugs
        ]
    }


def test_create_collection_with_own_permission_only_as_drafts(builder: Builder) -> None:
    client, admin, _ = builder
    writer = as_user(
        client, admin, "writer", create_role(client, admin, "writer-role", ["content:write:own"])
    )[1]
    reader = as_user(
        client, admin, "reader", create_role(client, admin, "reader-role", ["content:read"])
    )[1]
    slugs = ["sora", "sora-classes", "sora-visit"]
    data = drafts(*slugs)
    assert client.post(BATCH, json=data).status_code in (401, 403)
    assert client.post(BATCH, json=data, headers=reader).status_code == 403
    res = client.post(BATCH, json=data, headers=writer)
    assert res.status_code == 201, res.text
    assert res.json()["items"] == [{"slug": slug, "status": "draft"} for slug in slugs]
    for page in data["pages"]:
        address = PAGES + page["slug"]
        assert client.get(address).status_code == 404
        fields = client.get(address, headers=writer).json()["fields"]
        assert test_page_builder.without_generated_ids(fields) == page["fields"]
        assert client.get(address + "/versions/1", headers=admin).status_code == 200
    assert client.post(BATCH, json=data, headers=writer).status_code == 409


def test_reserved_taken_invalid_and_duplicate_addresses_never_replace_content(
    builder: Builder,
) -> None:
    client, admin, page = builder
    blocked = drafts("new", "open-studio", "blog", "en", "repeat", "repeat")
    res = client.post(BATCH, json=blocked, headers=admin)
    assert res.status_code == 409
    assert res.json()["detail"]["slugs"] == ["blog", "en", "open-studio", "repeat"]
    assert client.get(PAGES + "new", headers=admin).status_code == 404
    assert client.get(PAGES + "open-studio").json()["fields"] == page["fields"]
    for invalid in [
        {"slug": "a/b"},
        {"slug": "unfinished-"},
        {"status": "published"},
        {"publish_at": "2029-01-01"},
    ]:
        data = drafts("first", "last")
        data["pages"][-1].update(invalid)
        assert client.post(BATCH, json=data, headers=admin).status_code == 422
    data = drafts("first", "last")
    data["pages"][-1]["fields"]["blocks"][-1]["blocks"] = [{"type": "hero", "title": "Nested"}]
    assert client.post(BATCH, json=data, headers=admin).status_code == 422
    assert client.get(PAGES + "first", headers=admin).status_code == 404


def test_rollback_if_a_later_page_fails_after_first_flush(
    builder: Builder, monkeypatch: MonkeyPatch
) -> None:
    client, admin, _ = builder
    calls: list[str] = []

    async def check(
        *_args: object,
        slug: str,
        fields: dict[str, Any],
        meta: dict[str, Any] | None,
        **_kwargs: object,
    ) -> tuple[dict[str, Any], dict[str, Any] | None]:
        calls.append(slug)
        if slug == "second":
            raise HTTPException(503, "Plugin unavailable")
        return fields, meta

    monkeypatch.setattr("app.api.content.plugins_before_save", check)
    res = client.post(BATCH, json=drafts("first", "second", "third"), headers=admin)
    assert res.status_code == 503, res.text
    assert calls == ["first", "second"]
    for slug in ("first", "second", "third"):
        assert client.get(PAGES + slug, headers=admin).status_code == 404
