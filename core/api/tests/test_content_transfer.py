"""Imports and isolated field copies must never overwrite unreviewed content."""

import asyncio
import json
from datetime import timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import insert, select, update

from app.api import content
from app.core.datetimes import utc_now
from app.db.core_models import Content, User
from app.db.session import get_session_context
from tests.test_editorial import act
from tests.test_i18n import create_post
from tests.test_permissions import as_user, create_role

CONSENT = {"rights": True, "confirm": True}
PREVIEW = "/api/transfer/preview"
IMPORT = "/api/transfer/apply"
BOX = "/api/sandbox"
LIVE = "/api/content/post/"
WXR = """<?xml version="1.0" encoding="UTF-8" ?>
<rss version="2.0" xmlns:wp="http://wordpress.org/export/1.2/"
 xmlns:content="http://purl.org/rss/1.0/modules/content/">
 <channel><wp:wxr_version>1.2</wp:wxr_version>
 <item><title>New post</title><wp:post_type>post</wp:post_type><wp:status>publish</wp:status>
 <wp:post_name>new-post</wp:post_name>
 <content:encoded><![CDATA[<p style="color:red">Hi <em>there</em></p><script>ignored</script><img src="https://example.org/x"/>]]></content:encoded></item>
 <item><title>Secret</title><wp:post_type>post</wp:post_type><wp:status>private</wp:status>
 <content:encoded>Hidden</content:encoded></item>
 <item><wp:post_type>attachment</wp:post_type><wp:status>inherit</wp:status></item>
 <item><title>Locked</title><wp:post_type>page</wp:post_type><wp:status>publish</wp:status>
 <wp:post_password>protected</wp:post_password><content:encoded>Hidden</content:encoded></item>
 </channel></rss>"""


def test_wordpress_preview_sanitizes_and_only_creates_selected_drafts(api):
    c, h = api
    data = {"data": WXR}
    res = c.post(PREVIEW, headers=h, json={**CONSENT, **data})
    assert res.status_code == 200, res.text
    items = res.json()["items"]
    assert res.json()["format"] == "wxr"
    assert items[0]["fields"] == {"title": "New post", "body": "<p>Hi <em>there</em></p>"}
    assert all(item["issue"] == "skipped" for item in items[1:])
    assert "Secret" not in res.text and "Hidden" not in res.text
    assert c.get(LIVE + "new-post", headers=h).status_code == 404
    data["selection"] = [{"index": 1, "slug": "secret"}]
    assert c.post(IMPORT, headers=h, json={**CONSENT, **data}).status_code == 422
    data["selection"] = [{"index": 0, "slug": "new-post"}]
    assert c.post(IMPORT, headers=h, json={**CONSENT, **data}).status_code == 201
    assert c.get(LIVE + "new-post").status_code == 404
    assert c.get(LIVE + "new-post", headers=h).json()["status"] == "draft"
    assert c.post(IMPORT, headers=h, json={**CONSENT, **data}).status_code == 409


def test_csv_collisions_and_json_allowlist(api):
    c, h = api
    create_post(c, h)
    data = {
        "data": '\ufefftype,slug,title,body\r\npost,hello,Clash,First\r\npost,copy,"Second, part",Text\r\npost,copy,Third,Duplicate'
    }
    rows = c.post(PREVIEW, headers=h, json={**CONSENT, **data}).json()["items"]
    assert rows[0]["issue"] == rows[2]["issue"] == "duplicate"
    assert rows[1]["fields"]["title"] == "Second, part"
    data["selection"] = [{"index": 1, "slug": "copy"}, {"index": 0, "slug": "hello"}]
    assert c.post(IMPORT, headers=h, json={**CONSENT, **data}).status_code == 409
    assert c.get(LIVE + "copy", headers=h).status_code == 404
    data["selection"][1]["slug"] = "hello-2"
    assert c.post(IMPORT, headers=h, json={**CONSENT, **data}).status_code == 201
    assert c.get(LIVE + "hello").json()["version"] == 1
    data = {
        "data": json.dumps(
            {
                "items": [
                    {
                        "type": "page",
                        "title": "Página",
                        "content": "Text",
                        "publish_at": "2030-01-01",
                        "status": "published",
                        "admin": True,
                    }
                ]
            }
        )
    }
    assert (
        c.post(PREVIEW, headers=h, json={**CONSENT, **data}).json()["items"][0]["slug"] == "pagina"
    )
    data["selection"] = [{"index": 0, "slug": "page-copy"}]
    assert c.post(IMPORT, headers=h, json={**CONSENT, **data}).status_code == 201
    page = c.get("/api/content/page/page-copy", headers=h).json()
    assert page["status"] == "draft" and page["publish_at"] is None
    assert page["fields"] == {"title": "Página", "body": "<p>Text</p>"}


@pytest.mark.parametrize(
    "data", ["<rss>", "<!DOCTYPE rss><rss/>", "[", "title,nothing\nx,y", "[]", "\0"]
)
def test_rejects_invalid_exports(api, data):
    c, h = api
    assert c.post(PREVIEW, headers=h, json={**CONSENT, "data": data}).status_code == 422


def test_rejects_oversized_and_forged_selection(api):
    c, h = api
    for source in ("x" * (2 * 1024 * 1024 + 1), json.dumps([{}] * 201)):
        assert c.post(PREVIEW, headers=h, json={**CONSENT, "data": source}).status_code == 413
    data = {"data": WXR, "selection": [{"index": 0, "slug": "forged", "status": "published"}]}
    assert c.post(IMPORT, headers=h, json={**CONSENT, **data}).status_code == 422


def test_import_rolls_back_earlier_drafts_if_a_later_plugin_fails(api, monkeypatch):
    c, h = api
    data = {
        "data": "slug,title,body\nfirst,First,Ok\nsecond,Second,Error",
        "selection": [{"index": 0, "slug": "first"}, {"index": 1, "slug": "second"}],
    }
    calls = []

    async def check(*args, **kwargs):
        calls.append(kwargs["slug"])
        if kwargs["slug"] == "second":
            raise HTTPException(503, "Offline")
        return kwargs["fields"], kwargs["meta"]

    monkeypatch.setattr(content, "plugins_before_save", check)
    assert c.post(IMPORT, headers=h, json={**CONSENT, **data}).status_code == 503
    assert calls == ["first", "second"]
    for slug in calls:
        assert c.get(LIVE + slug, headers=h).status_code == 404


def sandbox(api, *slugs):
    c, h = api
    for slug in slugs:
        create_post(c, h, slug)
    box = c.post(BOX, headers=h, json={"name": "Next season"})
    assert box.status_code == 201, box.text
    path = BOX + "/" + box.json()["id"]
    result = c.get(path, headers=h)
    assert result.status_code == 200, result.text
    return path, result.json()["items"]


def test_sandbox_limits_apply_to_the_exact_filtered_set(api):
    c, h = api
    path = BOX + "/count"
    payload = {"name": "Selection"}
    assert c.post(BOX, headers=h, json=payload).status_code == 422

    async def seed():
        async with get_session_context() as session:
            actor = await session.scalar(select(User.id))
            await session.execute(
                insert(Content),
                [
                    {
                        "content_type_id": "post",
                        "slug": f"article-{i}",
                        "created_by": actor,
                        "updated_by": actor,
                        "fields": {"title": "Скидка 5%_сегодня" if i == 4 else "Скидка 50 сегодня"},
                    }
                    for i in range(5000)
                ],
            )
            await session.commit()

    asyncio.run(seed())
    assert c.get(path, headers=h).json() == {"count": 5000}
    assert c.post(BOX, headers=h, json=payload).status_code == 413
    for term in [None, "", "  ", "missing"]:
        assert c.post(BOX, headers=h, json={**payload, "q": term}).status_code == 422
    assert c.get(path, headers=h, params={"q": "ARTICLE-499"}).json() == {"count": 11}
    query = "  СКИДКА 5%_  "
    assert c.get(path, headers=h, params={"q": query}).json() == {"count": 1}
    payload.update(q=query, expected_count=2)
    assert c.post(BOX, headers=h, json=payload).status_code == 409
    assert c.get(BOX, headers=h).json()["items"] == []
    payload.update(expected_count=1)
    box = c.post(BOX, headers=h, json=payload)
    assert box.status_code == 201, box.text
    rows = c.get(BOX + "/" + box.json()["id"], headers=h).json()["items"]
    assert [row["slug"] for row in rows] == ["article-4"]


def save(api, path, row, title="Updated"):
    c, h = api
    url = path + "/entries/" + row["id"]
    edited = c.put(url, headers=h, json={"fields": {"title": title}, "lock": row["lock"]})
    assert edited.status_code == 200, edited.text
    return edited.json()


def approve(api, path, row):
    c, h = api
    result = c.post(
        path + "/entries/" + row["id"] + "/approve", headers=h, json={"lock": row["lock"]}
    )
    assert result.status_code == 200, result.text
    return result.json()


def apply(api, path, *rows):
    c, h = api
    return c.post(
        path + "/apply",
        headers=h,
        json={"entries": [{"id": r["id"], "lock": r["lock"]} for r in rows]},
    )


def test_approval_is_bound_to_copy_version_and_selection(api):
    c, h = api
    create_post(c, h, "draft", status="draft")
    box, rows = sandbox(api, "hello")
    assert len(rows) == 2
    assert c.get(box).status_code in (401, 403)
    draft, live = rows
    assert not live["conflict"]
    changed = save(api, box, live)
    assert changed["changes"] == [
        {"path": ["title"], "kind": "replace", "old": "Hello", "new": "Updated"}
    ]
    assert apply(api, box, changed).status_code == 409
    approved = approve(api, box, changed)
    assert c.get(LIVE + "hello").json()["fields"]["title"] == "Hello"
    second = save(api, box, approved, "Final")
    assert second["state"] == "changed"
    assert apply(api, box, approved).status_code == 409
    assert apply(api, box, second).status_code == 409
    first = approve(api, box, second)
    last = approve(api, box, save(api, box, draft))
    assert apply(api, box, first).json() == {"applied": 1}
    assert apply(api, box, first).status_code == 409
    assert c.get(LIVE + "hello").json()["fields"] == {"title": "Final", "body": "Text"}
    assert c.get(LIVE + "draft", headers=h).json()["version"] == 1
    assert apply(api, box, last).status_code == 200
    assert c.get(LIVE + "draft", headers=h).json()["status"] == "draft"
    assert c.delete(box, headers=h).status_code == 204
    assert c.get(box + "/entries/" + first["id"], headers=h).status_code == 404
    assert c.get(LIVE + "hello").json()["version"] == 2


def test_stale_copy_save_and_approval_are_refused(api):
    c, h = api
    box, [row] = sandbox(api, "hello")
    url = box + "/entries/" + row["id"]
    save(api, box, row, "Already saved")
    body = {"lock": row["lock"]}
    assert c.post(url + "/approve", headers=h, json=body).status_code == 409
    body["fields"] = {"title": "Old tab"}
    assert c.put(url, headers=h, json=body).status_code == 409
    assert c.get(url, headers=h).json()["fields"]["title"] == "Already saved"


@pytest.mark.parametrize("schedule", ["publish_at", "unpublish_at"])
def test_scheduled_original_cannot_be_approved(api, schedule):
    c, h = api
    create_post(c, h, status="draft" if schedule == "publish_at" else "published")
    future = (utc_now() + timedelta(days=1)).isoformat()
    assert c.put(LIVE + "hello", headers=h, json={schedule: future}).status_code == 200
    box, [row] = sandbox(api)
    assert row["conflict"]
    edited = save(api, box, row)
    url = box + "/entries/" + row["id"]
    assert c.post(url + "/approve", headers=h, json={"lock": edited["lock"]}).status_code == 409


@pytest.mark.parametrize("operation", ["change", "reuse", "editorial", "same_version_status"])
def test_changes_or_open_revisions_block_the_entire_batch(api, operation):
    c, h = api
    box, rows = sandbox(api, "another", "hello")
    selected = [approve(api, box, save(api, box, row)) for row in rows]
    if operation == "reuse":
        assert c.delete(LIVE + "hello", headers=h).status_code == 204
        create_post(c, h)
    elif operation == "editorial":
        act(c, h, "save", fields={"title": "Draft", "body": "Version"})
    elif operation == "same_version_status":

        async def unpublish():
            async with get_session_context() as session:
                await session.execute(
                    update(Content).where(Content.slug == "hello").values(status="draft")
                )
                await session.commit()

        asyncio.run(unpublish())
        assert c.get(LIVE + "hello", headers=h).json()["version"] == 1
    else:
        assert (
            c.put(LIVE + "hello", headers=h, json={"fields": {"title": "Newer"}}).status_code == 200
        )
    assert c.get(box, headers=h).json()["items"][1]["conflict"]
    result = apply(api, box, *selected)
    assert result.status_code == 409, result.text
    assert c.get(LIVE + "another").json()["version"] == 1
    assert all(row["state"] == "approved" for row in c.get(box, headers=h).json()["items"])


def test_only_publisher_and_revalidated_hook_can_promote(api, monkeypatch):
    c, h = api
    box, [row] = sandbox(api, "hello")
    _, writer = as_user(c, h, "writer", create_role(c, h, "writers", ["content:write"]))
    _, reader = as_user(c, h, "reader", create_role(c, h, "readers", ["content:write:own"]))
    assert c.get(BOX, headers=reader).status_code == 403
    assert c.post(PREVIEW, headers=reader, json={"data": WXR}).status_code == 403
    edited = save((c, writer), box, row)
    url = box + "/entries/" + row["id"]
    assert (
        c.post(url + "/approve", headers=writer, json={"lock": edited["lock"]}).status_code == 403
    )
    approved = approve(api, box, edited)
    assert apply((c, writer), box, approved).status_code == 403
    assert c.delete(box, headers=writer).status_code == 403

    async def changed(*args, **kwargs):
        return {"title": "Unreviewed", "body": "Text"}, None

    monkeypatch.setattr(content, "plugins_before_save", changed)
    assert apply(api, box, approved).status_code == 409
    assert c.get(LIVE + "hello").json()["version"] == 1

    async def blocked(*args, **kwargs):
        raise HTTPException(503, "Offline")

    monkeypatch.setattr(content, "plugins_before_save", blocked)
    assert apply(api, box, approved).status_code == 503
    assert c.get(url, headers=h).json()["state"] == "approved"
    assert c.get(LIVE + "hello").json()["version"] == 1
