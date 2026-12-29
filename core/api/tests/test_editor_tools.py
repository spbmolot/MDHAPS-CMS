"""Calendar moves and discussion targets must survive races without touching public data."""

import asyncio
from datetime import timedelta

from sqlalchemy import func, select, update

from app.core.datetimes import utc_now
from app.db.models.editor_tools import Discussion, DiscussionReply
from app.db.session import get_session_context
from tests import test_page_builder
from tests.test_api_keys import auth_key, create_key
from tests.test_editorial import act, state
from tests.test_i18n import create_locale
from tests.test_permissions import as_user, create_role
from tests.test_scheduling import assert_iso_utc, create_post, get_auth, process_due

builder = test_page_builder.builder

CAL = "/api/calendar"
LIBRARY = "/api/editor-content/post"
NOTES = "/api/editor-discussions/"


def month(**kwargs):
    return {
        "start": utc_now().isoformat(),
        "end": (utc_now() + timedelta(days=30)).isoformat(),
        **kwargs,
    }


def test_editor_content_searches_the_whole_type_without_fetching_bodies_or_hidden_drafts(api):
    c, h = api
    item = create_post(
        c, h, "house", fields={"title": "Загородный дом", "body": "<p>private draft</p>"}
    )
    create_post(c, h, "second", fields={"title": "100%_дом", "body": "Second"}, status="published")
    create_post(c, h, "third", fields={"title": "1000 дом", "body": "Third"}, status="published")
    _, viewer = as_user(c, h, "reader", create_role(c, h, "viewonly", ["versions:read"]))
    assert c.get(LIBRARY).status_code == 401
    assert c.get(LIBRARY, headers=auth_key(create_key(c, h, ["*"])["key"])).status_code == 403
    assert c.get(LIBRARY, headers=viewer, params={"status": "draft"}).json()["total"] == 2
    assert c.get(LIBRARY, headers=viewer, params={"q": "house"}).json()["items"] == []
    assert c.get(LIBRARY, headers=h, params={"q": "\x00"}).status_code == 422
    assert c.get(LIBRARY, headers=h, params={"q": "%_"}).json()["total"] == 1

    def read(**params):
        result = c.get(LIBRARY, headers=h, params={"limit": 1, **params})
        assert result.status_code == 200, result.text
        assert "private draft" not in result.text
        return result.json()

    assert read(q="  ЗАГОРОДНЫЙ  ")["items"][0]["id"] == item["id"]
    assert read(q="HouSe")["items"][0]["version"] == item["version"]
    assert read(q="ДОМ", status="published")["total"] == 2
    assert read(q="ДОМ")["pages"] == 3
    # SQLite timestamps can be equal. Paging must still cover all three ids.
    assert {read(q="ДОМ", page=n)["items"][0]["slug"] for n in (1, 2, 3)} == {
        "house",
        "second",
        "third",
    }
    missing = read(q="ДОМ", page=4)
    assert missing["items"] == [] and missing["total"] == 3


def test_calendar_pages_filter_titles_and_separate_plans_from_history(api):
    c, h = api
    now = utc_now()
    create_post(c, h, "first", fields={"title": "Дом в лесу", "body": "First"})
    create_post(c, h, "second", fields={"title": "Дом у реки", "body": "Second"})
    create_post(c, h, "third", fields={"title": "Парк", "body": "Third"})
    create_post(c, h, "existing", status="published")
    create_post(c, h, "planned", publish_at=(now + timedelta(days=3)).isoformat())
    create_post(c, h, "newer", status="published")

    def read(**params):
        body = month(start=(now - timedelta(days=1)).isoformat(), **params)
        response = c.get(CAL, headers=h, params=body)
        assert response.status_code == 200, response.text
        return response.json()

    first = read(q="ДОМ", queue=True, limit=1)
    second = read(q="ДОМ", queue=True, page=2, limit=1)
    assert first["more"] and not second["more"]
    assert {first["items"][0]["slug"], second["items"][0]["slug"]} == {"first", "second"}
    assert read(q="planned")["items"][0]["event"] == "publish"
    assert read(limit=1)["items"][0]["slug"] == "planned"
    assert read(q="existing")["items"][0]["event"] == "published"
    assert [item["slug"] for item in read(planned=True)["items"]] == ["planned"]


def test_calendar_plans_reschedules_and_checks_a_window(api):
    c, h = api
    now = utc_now()
    first = (now + timedelta(days=3)).isoformat()
    second = (now + timedelta(days=4)).isoformat()
    last = (now + timedelta(days=7)).isoformat()
    record = create_post(c, h, unpublish_at=last)
    path = CAL + "/" + record["id"]
    moves = {"event": "publish", "expected_version": 1, "at": first}
    assert c.get(CAL, headers=h, params=month(queue=True)).json()["items"][0]["id"] == record["id"]
    assert c.post(path, headers=h, json={**moves, "at": now.isoformat()}).status_code == 422
    assert c.post(path, headers=h, json={**moves, "at": "2042-05-01T12:00"}).status_code == 422
    assert c.post(path, headers=h, json={**moves, "at": last}).status_code == 422
    result = c.post(path, headers=h, json=moves)
    assert result.status_code == 200, result.text
    assert c.post(path, headers=h, json=moves).status_code == 409
    items = c.get(CAL, headers=h, params=month()).json()["items"]
    assert {r["event"] for r in items} == {"publish", "unpublish"}
    assert not c.get(CAL, headers=h, params=month(end=first)).json()["items"]
    assert (
        c.post(path, headers=h, json={**moves, "expected_version": 2, "at": second}).status_code
        == 200
    )
    assert_iso_utc(get_auth(c, h)["publish_at"], second)
    assert process_due(now + timedelta(days=3, hours=1)) == 0
    assert process_due(now + timedelta(days=5)) == 1
    live = get_auth(c, h)
    assert live["fields"] == record["fields"] and live["status"] == "published"
    assert (
        c.post(
            path,
            headers=h,
            json={"event": "unpublish", "at": None, "expected_version": live["version"]},
        ).status_code
        == 200
    )
    assert not get_auth(c, h)["unpublish_at"]
    assert process_due(now + timedelta(days=10)) == 0


def test_approved_release_moves_atomically_and_is_never_silently_replaced(api):
    c, h = api
    item = create_post(
        c, h, status="published", unpublish_at=(utc_now() + timedelta(days=8)).isoformat()
    )
    path = CAL + "/" + item["id"]
    act(c, h, "save", fields={"title": "Revised", "body": "Draft"})
    act(c, h, "submit")
    act(c, h, "approve")
    row = c.get(CAL, headers=h, params=month(queue=True)).json()["items"][0]
    assert row["event"] == "revision" and row["title"] == "Revised"
    data = {
        "expected_version": item["version"],
        "event": "revision",
        "revision_id": row["revision_id"],
        "lock": row["lock"],
        "at": (utc_now() + timedelta(days=1)).isoformat(),
    }
    assert c.post(path, headers=h, json=data).status_code == 200
    assert c.post(path, headers=h, json=data).status_code == 409
    assert (
        c.post(
            path,
            headers=h,
            json={"expected_version": item["version"], "event": "unpublish", "at": None},
        ).status_code
        == 409
    )
    events = c.get(CAL, headers=h, params=month()).json()["items"]
    scheduled = next(r for r in events if r["event"] == "revision")
    assert scheduled["lock"] > row["lock"]
    data["lock"] = scheduled["lock"]
    assert (
        c.post(
            path, headers=h, json={**data, "at": (utc_now() + timedelta(days=9)).isoformat()}
        ).status_code
        == 409
    )
    assert_iso_utc(state(c, h)["latest"]["publish_at"], data["at"])
    data["at"] = (utc_now() + timedelta(days=5)).isoformat()
    assert c.post(path, headers=h, json=data).status_code == 200
    assert process_due(utc_now() + timedelta(days=3)) == 0
    assert get_auth(c, h)["fields"]["title"] == "Hello"
    data.update(at=None, lock=state(c, h)["latest"]["lock"])
    assert c.post(path, headers=h, json=data).status_code == 200
    assert state(c, h)["revision"]["state"] == "approved"
    assert process_due(utc_now() + timedelta(days=6)) == 0


def test_reports_and_threads_are_private_and_workspace_scoped(api):
    c, h = api
    item = create_post(c, h, publish_at=(utc_now() + timedelta(days=2)).isoformat())
    note = NOTES + item["id"]
    key = auth_key(create_key(c, h, ["*"])["key"])
    _, other = as_user(c, h, "desk", create_role(c, h, "readonly", ["content:read"]))
    for path, params in [(CAL, month()), (note, {})]:
        assert c.get(path, params=params).status_code == 401
        assert c.get(path, params=params, headers=key).status_code == 403
    assert c.get(note, headers=other).status_code == 403
    assert not c.get(CAL, params=month(), headers=other).json()["items"]
    assert (
        c.post(
            CAL + "/" + item["id"],
            headers=other,
            json={"event": "publish", "expected_version": 1, "at": None},
        ).status_code
        == 403
    )
    assert (
        c.get(
            CAL, headers=h, params=month(end=(utc_now() + timedelta(days=49)).isoformat())
        ).status_code
        == 422
    )


def test_blocks_are_pinned_to_saved_versions_replies_and_resolution_are_optimistic(builder):
    c, h, page = builder
    live = "/api/content/page/open-studio"
    current = c.get(live, headers=h).json()
    path = NOTES + current["id"]
    targets = c.get(path, headers=h).json()["targets"]
    assert any(t["path"] == "blocks.0" and t["block_type"] == "hero" for t in targets)
    assert any(t["path"] == "blocks.1.items.0.title" for t in targets)
    payload = {
        "path": "blocks.0",
        "body": " Private draft notes ",
        "source_version": current["version"],
    }
    for invalid in [
        {"path": "blocks.8"},
        {"path": "blocks.0.nope"},
        {"body": "   "},
        {"body": "x" * 2001},
    ]:
        assert c.post(path, headers=h, json={**payload, **invalid}).status_code == 422
    made = c.post(path, headers=h, json=payload)
    assert made.status_code == 201, made.text
    root = NOTES + made.json()["id"]
    assert (
        c.post(root + "/reply", headers=h, json={"lock": 1, "body": "Looks good"}).status_code
        == 201
    )
    assert (
        c.post(root + "/resolve", headers=h, json={"lock": 1, "resolved": True}).status_code == 409
    )
    assert (
        c.post(root + "/resolve", headers=h, json={"lock": 2, "resolved": True}).status_code == 200
    )
    assert c.post(root + "/reply", headers=h, json={"lock": 3, "body": "Late"}).status_code == 409
    assert (
        c.post(root + "/resolve", headers=h, json={"lock": 3, "resolved": False}).status_code == 200
    )
    changed = c.put(
        live,
        headers=h,
        json={"fields": {"blocks": page["fields"]["blocks"][::-1]}, "expected_version": 1},
    )
    assert changed.status_code == 200
    assert c.post(path, headers=h, json=payload).status_code == 409
    thread = c.get(path, headers=h).json()["items"][0]
    assert thread["block_type"] == "hero" and thread["source_version"] == 1
    assert thread["path"] == "blocks.0" and thread["current_path"] == "blocks.3"
    assert thread["body"] == "Private draft notes" and thread["replies"][0]["body"] == "Looks good"
    assert not thread["resolved_at"] and thread["lock"] == 4
    assert "Private draft notes" not in c.get(live).text
    assert c.delete(live, headers=h).status_code == 204

    async def count():
        async with get_session_context() as session:
            for model in [Discussion, DiscussionReply]:
                assert await session.scalar(select(func.count()).select_from(model)) == 0

    asyncio.run(count())


def test_translated_copy_discussions_do_not_mix_with_source_or_other_content(api):
    c, h = api
    create_locale(c, h)
    record = create_post(c, h)
    other = create_post(c, h, slug="other")
    snap = act(
        c,
        h,
        "save",
        locale="ru",
        fields={"title": "Перевод"},
        translation_id=None,
        translation_version=None,
    )
    path = NOTES + record["id"]
    payload = {
        "path": "title",
        "source_version": 1,
        "body": "Уточнить термин",
        "locale": "ru",
        "revision_id": snap["id"],
    }
    assert c.post(NOTES + other["id"], headers=h, json=payload).status_code == 404
    assert c.post(path, headers=h, json=payload).status_code == 201
    assert not c.get(path, headers=h).json()["items"]
    comment = c.get(path, params={"locale": "ru", "revision": snap["id"]}, headers=h).json()[
        "items"
    ][0]
    assert comment["revision_number"] == 1 and comment["body"] == "Уточнить термин"
    assert get_auth(c, h)["version"] == 1


def test_publisher_needs_translation_release_permission_and_cannot_resolve_as_reviewer(api):
    c, h = api
    _, publisher = as_user(c, h, "chief", create_role(c, h, "chief", ["content:publish"]))
    _, reviewer = as_user(c, h, "reader", create_role(c, h, "reviewer", ["content:preview"]))
    create_locale(c, h)
    record = create_post(c, h)
    act(
        c,
        h,
        "save",
        locale="ru",
        fields={"title": "Перевод"},
        translation_id=None,
        translation_version=None,
    )
    act(c, h, "submit")
    act(c, h, "approve")
    row = c.get(CAL, headers=publisher, params=month(queue=True)).json()["items"][0]
    assert not row["editable"]
    data = {
        "event": "revision",
        "expected_version": 1,
        "revision_id": row["revision_id"],
        "lock": row["lock"],
        "at": (utc_now() + timedelta(days=7)).isoformat(),
    }
    assert c.post(CAL + "/" + record["id"], json=data, headers=publisher).status_code == 403
    note = c.post(
        NOTES + record["id"],
        headers=h,
        json={"source_version": 1, "body": "Review this", "path": "title"},
    ).json()
    path = NOTES + note["id"]
    assert (
        c.post(path + "/reply", headers=reviewer, json={"body": "Done", "lock": 1}).status_code
        == 201
    )
    payload = {"resolved": True, "lock": 2}
    assert c.post(path + "/resolve", headers=reviewer, json=payload).status_code == 403
    assert c.post(path + "/resolve", headers=publisher, json=payload).status_code == 200


def test_discussions_follow_fields_and_legacy_snapshots_but_not_copies(builder):
    client, headers, page = builder
    live = "/api/content/page/open-studio"
    record = client.get(live, headers=headers).json()
    path = NOTES + record["id"]
    for key in ("blocks.1.items.0.title", "blocks.1", "title"):
        response = client.post(
            path, headers=headers, json={"body": key, "path": key, "source_version": 1}
        )
        assert response.status_code == 201, response.text

    async def clear_legacy_anchor():
        async with get_session_context() as db:
            await db.execute(
                update(Discussion)
                .where(Discussion.path == "blocks.1")
                .values(block_id=None, block_suffix=None)
            )
            await db.commit()

    def paths():
        result = client.get(path, headers=headers).json()
        return {item["path"]: item["current_path"] for item in result["items"]}

    asyncio.run(clear_legacy_anchor())
    blocks = page["fields"]["blocks"]
    moved = blocks.pop(1)
    clone = {**moved, "_block_id": "a" * 32}
    blocks.insert(1, clone)
    blocks.append(moved)
    assert client.put(
        live, headers=headers, json={"fields": {"blocks": blocks}, "expected_version": 1}
    ).is_success
    assert paths() == {
        "blocks.1.items.0.title": "blocks.4.items.0.title",
        "blocks.1": "blocks.4",
        "title": None,
    }
    assert client.put(
        live, headers=headers, json={"fields": {"blocks": blocks[:-1]}, "expected_version": 2}
    ).is_success
    assert all(address is None for address in paths().values())


def test_translation_note_moves_with_the_innermost_saved_block(builder):
    from tests.test_editorial import body

    client, headers, page = builder
    create_locale(client, headers)
    work = "/api/editorial/page/open-studio"
    live = "/api/content/page/open-studio"
    path = NOTES + client.get(live, headers=headers).json()["id"]

    def save(fields):
        current = client.get(work, headers=headers).json()
        change = body(
            current,
            "save",
            locale="ru",
            fields=fields,
            translation_id=None,
            translation_version=None,
        )
        response = client.post(work, headers=headers, json=change)
        assert response.status_code == 200, response.text
        return response.json()["id"]

    first = save(page["fields"])
    assert client.post(
        path,
        headers=headers,
        json={
            "locale": "ru",
            "revision_id": first,
            "source_version": 1,
            "path": "blocks.0.title",
            "body": "Please shorten",
        },
    ).is_success
    second = save({**page["fields"], "blocks": page["fields"]["blocks"][::-1]})
    for revision, expected in ((first, "blocks.0.title"), (second, "blocks.3.title")):
        thread = client.get(
            path, headers=headers, params={"locale": "ru", "revision": revision}
        ).json()["items"][0]
        assert thread["revision_id"] == first and thread["current_path"] == expected
        assert not client.get(path, headers=headers, params={"revision": revision}).json()["items"]
