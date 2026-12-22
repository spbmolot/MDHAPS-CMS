"""Check scale-sensitive public and editor views against real stored data."""
import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import update

from app.db.core_models import Content
from app.db.session import get_session_context
from tests.test_i18n import create_locale, create_post, create_translation
from tests.test_permissions import as_user, create_role

ACTIVITY = "/api/admin/activity"


def test_activity_counts_whole_month_and_latest_changes_with_local_boundaries(api):
    client, admin = api
    owner = client.get("/api/auth/me", headers=admin).json()["id"]
    _, reader = as_user(
        client, admin, "history", create_role(client, admin, "history-only", ["versions:read"])
    )
    _, denied = as_user(
        client, admin, "analyst", create_role(client, admin, "counts", ["analytics:read"])
    )
    midnight = datetime(2026, 4, 1, 22, tzinfo=UTC)
    start = midnight - timedelta(days=1)
    # Six days ago was before the switch to summer time.
    days = [midnight - timedelta(days=6 - i) + timedelta(hours=int(i < 3)) for i in range(8)]

    async def populate():
        async with get_session_context() as session:
            for i in range(110):
                session.add(
                    Content(
                        content_type_id="post",
                        slug=f"story-{i}",
                        version=1,
                        created_by=owner,
                        updated_by=owner,
                        status="published" if i else "draft",
                        fields={"title": str(i), "body": "not needed"},
                        created_at=days[0] + timedelta(seconds=i),
                        updated_at=start if i == 1 else days[3] - timedelta(seconds=1),
                    )
                )
            await session.flush()
            await session.execute(
                update(Content).where(Content.slug == "story-0").values(updated_at=midnight)
            )
            await session.commit()

    asyncio.run(populate())
    params = {"boundary": [t.isoformat() for t in [start, *days]]}
    response = client.get(ACTIVITY, headers=admin, params=params)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["total"] == 110 and data["month"] == 2
    assert data["days"] == [0, 0, 108, 0, 0, 1, 1]
    assert len(data["items"]) == 6
    assert data["items"][0]["slug"] == "story-0"
    assert data["items"][1]["fields"] == {"title": "1"}
    assert "not needed" not in response.text
    restricted = client.get(ACTIVITY, headers=reader, params=params).json()
    assert restricted["total"] == 109 and restricted["month"] == 1
    assert "story-0" not in str(restricted)
    assert client.get(ACTIVITY, headers=denied).status_code == 403
    assert client.get(ACTIVITY).status_code in (401, 403)
    assert (
        client.get(ACTIVITY, headers=admin, params={"boundary": start.isoformat()}).status_code
        == 422
    )
    assert (
        client.get(
            ACTIVITY, headers=admin, params={"boundary": list(reversed(params["boundary"]))}
        ).status_code
        == 422
    )


def test_public_neighbours_include_old_posts_and_only_live_accurate_translations(api):
    client, admin = api
    create_locale(client, admin)
    for slug, tag in [
        ("first", "original"),
        ("middle", "original"),
        ("next", "один"),
        ("further", "один, два"),
    ]:
        create_post(client, admin, slug, fields={"title": slug, "body": "Content", "tags": tag})
    create_post(client, admin, "private", status="draft")
    create_translation(
        client, admin, "middle", "ru", "published", fields={"title": "Сад", "tags": "один, два"}
    )
    create_translation(
        client, admin, "first", "ru", "published", fields={"title": "Сквер", "tags": "один"}
    )
    create_translation(
        client, admin, "next", "ru", "draft", fields={"title": "Секрет", "tags": "два"}
    )

    async def dates():
        async with get_session_context() as session:
            for index, name in enumerate(["first", "private", "middle", "next", "further"]):
                await session.execute(
                    update(Content)
                    .where(Content.slug == name)
                    .values(published_at=datetime(2026, 2, 1 + index, tzinfo=UTC))
                )
            await session.commit()

    asyncio.run(dates())

    def view(slug, language):
        return client.get(
            f"/api/content/post/{slug}/navigation", headers=admin, params={"locale": language}
        )

    assert view("private", "ru").status_code == 404
    assert view("missing", "en").status_code == 404
    data = view("middle", "ru").json()
    assert data["newer"] == {"slug": "next", "fields": {"title": "next"}}
    assert data["older"] == {"slug": "first", "fields": {"title": "Сквер"}}
    assert [item["slug"] for item in data["related"]] == ["further", "next", "first"]
    assert "Секрет" not in str(data) and "private" not in str(data)
    assert [item["slug"] for item in view("middle", "de").json()["related"]] == ["first"]
    assert view("first", "ru").json()["older"] is None
    assert view("further", "ru").json()["newer"] is None
