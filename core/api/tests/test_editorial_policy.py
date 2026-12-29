"""Two-person publishing must also hold outside the editorial UI."""

import asyncio
from datetime import timedelta

from sqlalchemy import select

from app.api import editorial
from app.core.datetimes import utc_now
from app.db.models.editorial import EditorialRevision
from app.db.session import get_session_context
from app.services.scheduling import process_due_content
from tests.test_api_keys import auth_key, create_key
from tests.test_content_transfer import apply, approve, sandbox, save
from tests.test_editorial import LIVE, RU, act, state
from tests.test_i18n import add_user, bearer, create_locale, create_post, create_translation
from tests.test_permissions import create_role

POLICY = "/api/editorial/policy"
DRAFT = {"title": "Independent review", "body": "Reviewed"}
ON = {"enabled": True, "version": 1}


def enable(client, admin):
    response = client.put(POLICY, json=ON, headers=admin)
    assert response.status_code == 200, response.text
    assert response.json() == {"enabled": True, "version": 2}


def colleague(client, admin, name="reviewer", grants=None):
    role = create_role(client, admin, name, grants or ["content:publish", "translations:publish"])
    uid = add_user(client, admin, name, role)
    return role, uid, bearer(client, name)


def test_independent_review_switch_and_assignment(api):
    client, author = api
    _, uid, reviewer = colleague(client, author)
    assert client.get(POLICY).status_code == 401
    assert client.get(POLICY, headers=reviewer).json() == {"version": 1, "enabled": False}
    assert client.put(POLICY, json=ON, headers=reviewer).status_code == 403
    assert client.put(POLICY, json=dict(ON, enabled="false"), headers=author).status_code == 422
    enable(client, author)
    assert client.put(POLICY, json=dict(ON, enabled=False), headers=author).status_code == 409
    draft = create_post(client, author, status="draft")
    act(client, author, "save", fields=DRAFT)
    view = state(client, author)
    assert view["require_independent_review"]
    assert [p["id"] for p in view["people"]] == [uid]
    act(client, author, "assign", 403, assignee=draft["created_by"])
    act(client, author, "submit")
    act(client, author, "approve", 403)
    assert not state(client, author)["can_approve"]
    assert state(client, reviewer)["can_approve"]
    act(client, author, "assign", assignee=uid)
    act(client, reviewer, "approve")
    act(client, author, "reopen")
    assert state(client, author)["revision"]["reviewer"] is None
    act(client, author, "save", fields=dict(DRAFT, title="Correction"))
    act(client, author, "publish", 409)
    act(client, author, "submit")
    act(client, reviewer, "approve")
    act(client, author, "publish")
    assert client.get(LIVE).json()["fields"]["title"] == "Correction"


def test_cannot_approve_after_another_contributor_saves(api):
    client, author = api
    _, _, translator = colleague(client, author, "translator")
    _, _, reviewer = colleague(client, author)
    _, _, limited = colleague(client, author, "limited", ["content:publish"])
    create_post(client, author)
    create_locale(client, author)
    enable(client, author)
    act(client, author, "save", fields=DRAFT)
    act(client, translator, "save", locale="ru", fields={"title": "Перевод"})
    act(client, translator, "submit")
    for forbidden in (author, translator, limited):
        act(client, forbidden, "approve", 403)
    act(client, reviewer, "approve")
    act(client, author, "publish")
    assert client.get(RU).json()["fields"]["title"] == "Перевод"


def test_direct_release_paths_and_existing_self_approval_are_blocked(api):
    client, admin = api
    create_post(client, admin)
    create_locale(client, admin)
    create_translation(client, admin, "hello", "ru", "published")
    act(client, admin, "save", fields=DRAFT)
    act(client, admin, "submit")
    act(client, admin, "approve")
    enable(client, admin)
    assert not state(client, admin)["review_valid"]
    act(client, admin, "publish", 409)
    act(client, admin, "schedule", 409, publish_at=(utc_now() + timedelta(hours=1)).isoformat())
    next_post = {"content_type_id": "post", "slug": "next", "status": "published", "fields": DRAFT}
    for request in (
        client.post("/api/content/post", json=next_post, headers=admin),
        client.post(
            "/api/content/post",
            json=dict(
                next_post, status="draft", publish_at=(utc_now() + timedelta(hours=1)).isoformat()
            ),
            headers=admin,
        ),
        client.put(LIVE, json={"fields": DRAFT}, headers=admin),
        client.post(LIVE + "/publish", headers=admin),
        client.post(LIVE + "/versions/1/restore", headers=admin),
        client.put(RU, json={"fields": {"title": "Changed"}}, headers=admin),
    ):
        assert request.status_code == 409, request.text
        assert request.json()["detail"]["code"] == "independent_review_required"
    assert client.get(LIVE).json()["fields"]["title"] == "Hello"
    assert client.get(RU).json()["fields"]["title"] == "Привет"
    assert (
        client.put(POLICY, json={"enabled": False, "version": 2}, headers=admin).status_code == 200
    )
    act(client, admin, "publish")


def test_schedule_requires_active_independent_reviewer(api):
    client, author = api
    role, _, reviewer = colleague(client, author)
    when = utc_now() + timedelta(hours=1)
    scheduled = client.post(
        "/api/content/post",
        headers=author,
        json={
            "content_type_id": "post",
            "slug": "prior",
            "fields": DRAFT,
            "status": "draft",
            "publish_at": when.isoformat(),
        },
    )
    assert scheduled.status_code == 201, scheduled.text
    create_post(client, author)
    enable(client, author)
    act(client, author, "save", fields=DRAFT)
    act(client, author, "submit")
    act(client, reviewer, "approve")
    act(client, author, "schedule", publish_at=when.isoformat())
    assert (
        client.patch(
            "/api/admin/roles/" + role, headers=author, json={"permissions": ["content:read"]}
        ).status_code
        == 200
    )
    assert asyncio.run(process_due_content(when)) == 0
    assert state(client, author)["revision"]["state"] == "changes"
    assert client.get("/api/content/post/prior").status_code == 404
    assert client.get(LIVE).json()["fields"]["title"] == "Hello"


def test_old_review_chain_and_ordinary_draft_contributions(api):
    client, admin = api
    _, _, first = colleague(client, admin, "first")
    _, _, second = colleague(client, admin, "second")
    _, _, third = colleague(client, admin, "third")
    create_post(client, admin, status="draft")
    assert client.put(LIVE, headers=first, json={"fields": DRAFT}).status_code == 200
    assert client.put(LIVE, headers=admin, json={"fields": {"title": "Later"}}).status_code == 200
    act(client, second, "save", fields=DRAFT)
    act(client, admin, "save", fields=dict(DRAFT, title="New"))
    enable(client, admin)
    act(client, admin, "submit")
    act(client, first, "approve", 403)

    async def legacy():
        async with get_session_context() as db:
            for row in await db.scalars(select(EditorialRevision)):
                row.data = {key: value for key, value in row.data.items() if key != "contributors"}
            await db.commit()

    asyncio.run(legacy())
    act(client, second, "approve", 403)
    act(client, third, "approve")
    act(client, admin, "publish")


def test_plugin_cannot_change_reviewed_snapshot_and_independent_schedule_succeeds(api, monkeypatch):
    client, admin = api
    _, _, reviewer = colleague(client, admin)
    create_post(client, admin)
    enable(client, admin)
    act(client, admin, "save", fields=DRAFT)
    act(client, admin, "submit")
    act(client, reviewer, "approve")

    async def alter(*args, **kwargs):
        return kwargs["fields"], {"description": "Not reviewed"}

    with monkeypatch.context() as temporary:
        temporary.setattr(editorial, "plugins_before_save", alter)
        act(client, admin, "publish", 409)
    assert client.get(LIVE).json()["fields"]["title"] == "Hello"
    when = utc_now() + timedelta(hours=1)
    act(client, admin, "schedule", publish_at=when.isoformat())
    assert asyncio.run(process_due_content(when)) == 1
    assert client.get(LIVE).json()["fields"]["title"] == DRAFT["title"]


def test_sandbox_and_keys_cannot_bypass_independent_review(api):
    client, admin = api
    _, _, reviewer = colleague(client, admin)
    path, rows = sandbox(api, "hello")
    row = save(api, path, rows[0])
    machine = auth_key(create_key(client, admin, ["read:content"])["key"])
    assert client.put(POLICY, headers=machine, json=ON).status_code == 403
    enable(client, admin)
    assert (
        client.post(
            path + "/entries/" + row["id"] + "/approve", headers=admin, json={"lock": row["lock"]}
        ).status_code
        == 403
    )
    approved = approve((client, reviewer), path, row)
    assert apply(api, path, approved).status_code == 409
    assert client.get(LIVE).json()["fields"]["title"] == "Hello"
