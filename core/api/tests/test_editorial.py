import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest

from app.api import editorial
from app.core.datetimes import utc_now
from app.services import scheduling
from app.services.scheduling import process_due_content
from tests.test_audit_log import one_audit
from tests.test_events import add_webhook
from tests.test_i18n import add_user, bearer, create_locale, create_post, create_translation, roles
from tests.test_scheduling import assert_hidden
from tests.test_scheduling import create_post as create_scheduled_post
from tests.test_sync_jobs import configure_theme, queue

URL = "/api/editorial/post/hello"
LIVE = "/api/content/post/hello"
RU = "/api/i18n/content/post/hello/translations/ru"


def state(client, headers):
    r = client.get(URL, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def body(view, action, **kwargs):
    row = view["latest"] or {}
    return dict(
        action=action,
        base_version=view["base_version"],
        expected_id=row.get("id"),
        expected_lock=row.get("lock"),
        **kwargs,
    )


def act(client, headers, action, code=200, **kwargs):
    r = client.post(URL, json=body(state(client, headers), action, **kwargs), headers=headers)
    assert r.status_code == code, r.text
    return r.json()


def test_preview_and_atomic_publication(api):
    c, h = api
    create_locale(c, h)
    create_post(c, h)
    tr = create_translation(c, h, "hello", "ru", "published")
    assert c.get(URL).status_code == 401
    initial = state(c, h)
    row = act(c, h, "save", fields={"title": "New", "body": "Text"})
    assert c.post(URL, headers=h, json=body(initial, "save", fields={})).status_code == 409
    other = act(
        c,
        h,
        "save",
        locale="ru",
        fields={"title": "Новый"},
        translation_id=tr["id"],
        translation_version=1,
    )
    token = c.post(URL + "/" + other["id"] + "/preview", headers=h).json()["preview_token"]
    act(c, h, "save", fields={"title": "Later", "body": "Text"})
    assert c.get(LIVE, params={"draft_token": token}).json()["fields"]["title"] == "New"
    assert c.get(RU, params={"draft_token": token}).json()["fields"]["title"] == "Новый"
    assert c.get(RU).json()["fields"]["title"] == "Привет"
    assert c.get(LIVE).json()["fields"]["title"] == "Hello"
    query = '{ post(slug: "hello") { title } }'
    assert c.post("/api/graphql", json={"query": query}).json()["data"]["post"]["title"] == "Hello"
    assert state(c, h)["revision"]["translations"]["ru"]["source_revision"] == row["number"]
    act(c, h, "submit", 409)
    act(
        c,
        h,
        "save",
        locale="ru",
        fields={"title": "Позже"},
        translation_id=tr["id"],
        translation_version=1,
    )
    act(c, h, "submit")
    act(c, h, "approve")
    publish = body(state(c, h), "publish")
    for _ in range(2):
        assert c.post(URL, json=publish, headers=h).json()["published_version"] == 2
    assert c.get(LIVE).json()["fields"]["title"] == "Later"
    assert c.get(RU).json()["source_version"] == 2
    assert c.get(RU).json()["fields"]["title"] == "Позже"
    act(c, h, "undo", revision=publish["expected_id"])
    for action in ("submit", "approve", "publish"):
        act(c, h, action)
    assert c.get(LIVE).json()["fields"]["title"] == "Hello"
    assert c.get(RU).json()["fields"]["title"] == "Привет"


def test_editorial_review_keeps_old_numbers_visible_until_confirmed(api):
    c, h = api
    create_locale(c, h)
    create_post(c, h)
    assert c.put(LIVE, headers=h, json={"fields": {"title": "12 weeks"}}).is_success
    tr = create_translation(c, h, "hello", "ru", "published")
    act(c, h, "save", fields={"title": "16 weeks", "body": "Text"})
    act(c, h, "save", locale="ru", fields={"title": "12 недель"},
        translation_id=tr["id"], translation_version=1)
    error = act(c, h, "submit", 422)
    assert error["detail"]["code"] == "review_numbers"
    assert error["detail"]["locale"] == "ru"
    check = error["detail"]["checks"][0]
    assert (check["field"], check["numbers"][0]["value"]) == ("title", "12")
    act(c, h, "submit", 422, confirm_numbers=True)
    act(c, h, "submit", number_confirmations=[check["numbers"][0]["id"]])


def test_schedule_pin_and_cancel(api):
    c, h = api
    create_post(c, h)
    for action in ("save", "submit", "approve"):
        act(c, h, action, fields={"title": "Tomorrow", "body": "Hi"})
    when = utc_now() + timedelta(hours=2)
    act(c, h, "schedule", publish_at=when.isoformat())
    act(c, h, "save", 409, fields={"title": "Wrong"})
    act(c, h, "cancel")
    assert asyncio.run(process_due_content(when)) == 0
    act(c, h, "schedule", publish_at=when.isoformat())
    assert asyncio.run(process_due_content()) == 0

    def tick(_):
        return asyncio.run(process_due_content(when + timedelta(seconds=2)))

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(tick, range(2))) == 1
    assert tick(None) == 0
    assert c.get(LIVE).json()["fields"]["title"] == "Tomorrow"
    assert c.get(LIVE).json()["version"] == 2


@pytest.mark.parametrize("status", ["draft", "published"])
def test_editorial_release_misses_window_without_publishing_snapshot(api, monkeypatch, status):
    c, h = api
    start = utc_now() + timedelta(hours=1)
    end = start + timedelta(hours=1)
    post = create_scheduled_post(c, h, status=status, unpublish_at=end.isoformat())
    act(c, h, "save", fields={"title": "Missed", "body": "Private"})
    act(c, h, "submit")
    act(c, h, "approve")
    act(c, h, "schedule", publish_at=start.isoformat())
    hook = add_webhook(c, h, ["content.published", "content.updated", "content.unpublished"])
    configure_theme(monkeypatch)
    before = {job.id for job in asyncio.run(queue())}
    events = []

    async def record(deliveries, snapshot):
        events.extend(deliveries)

    monkeypatch.setattr(scheduling, "handle_content_event", record)
    with ThreadPoolExecutor(2) as pool:
        results = pool.map(lambda _: asyncio.run(process_due_content(end)), range(2))
        assert sum(results) == 1
    assert asyncio.run(process_due_content(end)) == 0
    assert_hidden(c)
    saved = c.get(LIVE, headers=h).json()
    assert saved["fields"]["title"] == "Hello"
    assert saved["unpublish_at"] is None
    revision = state(c, h)["revision"]
    assert revision["state"] == "changes" and revision["publish_at"] is None
    assert revision["fields"]["title"] == "Missed" and revision["published_version"] is None
    audit = one_audit(c, h, action="editorial.schedule_expired", entity_id=post["id"])
    assert audit["payload"]["revision"] == revision["number"]
    assert datetime.fromisoformat(audit["payload"]["publish_at"]) == start
    expected = ["content.unpublished"] if status == "published" else []
    assert events == expected
    deliveries = c.get(f"/api/webhooks/{hook}/deliveries", headers=h).json()["items"]
    assert len(deliveries) == len(expected)
    added = [job for job in asyncio.run(queue()) if job.id not in before]
    assert sorted(job.channel for job in added) == (["search", "theme"] if expected else [])
    # A missed release can still be edited and submitted for a fresh review.
    act(c, h, "save", fields={"title": "Rescheduled", "body": "New text"})
    act(c, h, "submit")


def test_editorial_check_running_past_deadline_rolls_back(api, monkeypatch):
    c, h = api
    current = utc_now() + timedelta(hours=1)
    end = current + timedelta(seconds=2)
    create_scheduled_post(c, h, unpublish_at=end.isoformat())
    act(c, h, "save", fields={"title": "Late", "body": "Private"})
    act(c, h, "submit")
    act(c, h, "approve")
    act(c, h, "schedule", publish_at=current.isoformat())
    before = {job.id for job in asyncio.run(queue())}
    monkeypatch.setattr(scheduling, "utc_now", lambda: current)
    monkeypatch.setattr(editorial, "utc_now", lambda: current)
    validate = editorial.plugins_before_save

    async def slow_check(*args, **kwargs):
        nonlocal current
        current = end
        return await validate(*args, **kwargs)

    monkeypatch.setattr(editorial, "plugins_before_save", slow_check)
    assert asyncio.run(process_due_content()) == 0
    assert current == end
    assert_hidden(c)
    assert state(c, h)["revision"]["state"] == "scheduled"
    assert asyncio.run(process_due_content()) == 1
    assert state(c, h)["revision"]["state"] == "changes"
    assert_hidden(c)
    assert {job.id for job in asyncio.run(queue())} == before


def test_translation_author_cannot_publish(api):
    c, h = api
    create_locale(c, h)
    create_post(c, h)
    create_translation(c, h, "hello", "ru", "published")
    c.post("/api/admin/roles", headers=h, json={"name": "contributor"})
    add_user(c, h, "writer", roles(c, h)["contributor"])
    w = bearer(c, "writer")
    assert c.put(RU, headers=w, json={"fields": {"title": "Bad"}}).status_code == 403
    act(c, w, "save", 403, fields={"title": "Bad"})
    tr = state(c, w)["languages"]["ru"]
    act(
        c,
        w,
        "save",
        locale="ru",
        fields={"title": "Перевод"},
        translation_id=tr["id"],
        translation_version=tr["version"],
    )
    reviewer = state(c, h)["people"][0]["id"]
    act(c, w, "assign", assignee=reviewer)
    act(c, w, "submit")
    act(c, w, "approve", 403)
    act(c, h, "request_changes", note="Needs work")
    assert state(c, w)["revision"]["note"] == "Needs work"
    act(c, w, "submit")
    act(c, h, "approve")
    act(c, w, "publish", 403)
    assert c.put(RU, headers=h, json={"fields": {"title": "Changed"}}).status_code == 200
    act(c, h, "publish", 409)
    assert c.get(LIVE).json()["version"] == 1


def test_reviewer_and_schedule_permissions_are_checked_at_execution(api):
    from tests.test_permissions import create_role

    c, h = api
    create_post(c, h)
    role = create_role(c, h, "publisher", ["content:publish"])
    uid = add_user(c, h, "lead", role)
    lead = bearer(c, "lead")
    act(c, h, "save", fields={"title": "Approved", "body": "Next"})
    act(c, h, "assign", assignee=uid)
    act(c, h, "submit")
    act(c, h, "approve", 403)
    assert c.get("/api/editorial", headers=lead).json()[0]["state"] == "review"
    act(c, lead, "approve")
    when = utc_now() + timedelta(hours=1)
    act(c, lead, "schedule", publish_at=when.isoformat())
    assert (
        c.patch(
            "/api/admin/roles/" + role, headers=h, json={"permissions": ["content:read"]}
        ).status_code
        == 200
    )
    assert asyncio.run(process_due_content(when)) == 0
    assert state(c, h)["revision"]["state"] == "changes"
    assert c.get(LIVE).json()["fields"]["title"] == "Hello"


def test_schema_validation_and_live_edit_do_not_destroy_work(api):
    c, h = api
    create_post(c, h)
    first = act(c, h, "save", fields={"title": "", "body": "Work in progress"})
    act(c, h, "submit", 422)
    act(c, h, "save", fields={"title": "Valid", "body": "New"})
    act(c, h, "restore", revision=first["id"])
    assert state(c, h)["revision"]["fields"]["body"] == "Work in progress"
    act(c, h, "save", fields={"title": "Valid", "body": "New"})
    act(c, h, "submit")
    act(c, h, "approve")
    assert c.put(LIVE, headers=h, json={"fields": {"title": "Live change"}}).status_code == 200
    act(c, h, "publish", 409)
    assert state(c, h)["revision"]["fields"]["title"] == "Valid"
    assert c.get(LIVE).json()["fields"]["title"] == "Live change"
    act(c, h, "discard")
    assert state(c, h)["revision"] is None
