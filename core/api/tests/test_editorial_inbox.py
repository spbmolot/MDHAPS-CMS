"""Coverage for the paginated editorial inbox on both supported databases."""
import asyncio
from datetime import timedelta

from sqlalchemy import select

from app.core.datetimes import utc_now
from app.db.core_models import Content, User
from app.db.models.editorial import EditorialRevision
from app.db.session import get_session_context
from tests.test_permissions import as_user, create_role

URL = "/api/editorial"


async def prepare(size, owner=None):
    async with get_session_context() as session:
        admin = await session.scalar(select(User.id).where(User.username == "admin"))
        now = utc_now()
        for i in range(size):
            # Only the oldest item requires review. Many rows have the same timestamp.
            creator = owner if owner and i == 0 else admin
            entry = Content(
                slug=f"inbox-{i}", content_type_id="post", created_by=creator, updated_by=creator,
                fields={"title": "Live"},
            )
            entry.revisions.append(EditorialRevision(
                base_version=1, number=1, author=creator, assignee=(owner or admin) if i == 0 else owner,
                state="review" if i == 0 else "editing",
                data={"fields": {"title": f"Draft {i}"}, "translations": {}},
                created_at=now if i else now - timedelta(minutes=1),
            ))
            session.add(entry)
        await session.commit()


def test_every_open_revision_reachable_in_stable_order(api):
    client, headers = api
    asyncio.run(prepare(1000))

    def inbox(**params):
        response = client.get(URL, params=params, headers=headers)
        assert response.status_code == 200, response.text
        return response.json()

    legacy = inbox()
    assert len(legacy) == 150
    assert legacy[0]["title"].startswith("Draft ")
    assert [r["id"] for r in legacy] == sorted((r["id"] for r in legacy), reverse=True)
    assert inbox(state="review") == inbox(assigned_to_me=True) == inbox(offset=999)
    assert inbox(state="review")[0]["slug"] == "inbox-0"
    assert inbox(state="approved", paged=True) == {"items": [], "next_cursor": None}

    page = inbox(paged=True, limit=30)
    assert page["items"] == legacy[:30]
    slugs = [r["slug"] for r in page["items"]]
    # Removing a completed task before the cursor must not skip the next task.
    async def close_first():
        async with get_session_context() as session:
            row = await session.get(EditorialRevision, legacy[0]["id"])
            row.state = "discarded"
            await session.commit()

    asyncio.run(close_first())
    for _ in range(34):
        if page["next_cursor"] is None:
            break
        page = inbox(paged=True, limit=30, cursor=page["next_cursor"])
        slugs.extend(r["slug"] for r in page["items"])
    assert page["next_cursor"] is None
    assert len(slugs) == len(set(slugs)) == 1000
    assert slugs[-1] == "inbox-0"
    for params in ({"limit": 0}, {"limit": 151}, {"offset": -1}, {"state": "bogus"},
                   {"cursor": "bad"}, {"cursor": "2026-01-01/abc"}):
        assert client.get(URL, headers=headers, params=params).status_code == 422


def test_inbox_applies_access_before_pagination(api):
    client, admin = api
    role = create_role(client, admin, "own-drafts", ["content:write:own"])
    uid, editor = as_user(client, admin, "ownworker", role)
    asyncio.run(prepare(153, uid))
    # All are assigned, but this role can only open content it created.
    response = client.get(URL, params={"limit": 1, "paged": True, "assigned_to_me": True}, headers=editor)
    assert response.status_code == 200
    assert [r["slug"] for r in response.json()["items"]] == ["inbox-0"]
    assert response.json()["next_cursor"] is None
    assert client.get(URL, headers=admin, params={"assigned_to_me": True}).json() == []
