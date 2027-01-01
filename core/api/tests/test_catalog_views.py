"""Check scale-sensitive public and editor views against real stored data."""
import asyncio
from datetime import UTC, datetime, timedelta

from sqlalchemy import event, select, update

from app.api.catalog_views import _TAG_BATCH, navigation
from app.db.core_models import Content, User
from app.db.models.translation import ContentTranslation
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


def test_navigation_reuses_statements_but_not_locale_or_publication_state(api):
    client, admin = api
    create_locale(client, admin, "en", "English", "English", is_default=True)
    create_locale(client, admin, "ru")
    for slug in ("park", "garden"):
        create_post(client, admin, slug, fields={"title": slug, "body": "Text", "tags": "city"})
    create_translation(
        client, admin, "garden", "ru", "published", fields={"title": "Сад", "tags": "city"}
    )

    async def check_reuse():
        async with get_session_context() as session:
            connection = (await session.connection()).sync_connection
            statements = []

            def record(conn, clause, multiparams, params, options):
                statements.append(clause)

            event.listen(connection, "before_execute", record)
            try:
                first = await navigation("park", session, "ru")
                second = await navigation("garden", session, "en")
            finally:
                event.remove(connection, "before_execute", record)
            assert first["related"][0]["fields"]["title"] == "Сад"
            assert second["related"][0]["fields"]["title"] == "park"
            # Anchor, ordered tags of recent posts, then visible cards.
            assert len(statements) == 6
            assert all(a is b for a, b in zip(statements[:3], statements[3:], strict=True))

    asyncio.run(check_reuse())

    def view():
        response = client.get("/api/content/post/park/navigation", params={"locale": "ru"})
        assert response.status_code == 200, response.text
        return response.json()

    def check_title(title):
        data = view()
        neighbour = data["newer"] or data["older"]
        assert neighbour["fields"]["title"] == title
        assert [item["fields"]["title"] for item in data["related"]] == [title]

    check_title("Сад")
    for active in (False, True):
        response = client.put("/api/i18n/locales/ru", headers=admin, json={"is_active": active})
        assert response.status_code == 200, response.text
        check_title("Сад" if active else "garden")

    base = "/api/content/post/garden"
    assert client.post(base + "/unpublish", headers=admin).status_code == 200
    assert view() == {"newer": None, "older": None, "related": []}
    assert client.get(base + "/navigation", params={"locale": "ru"}).status_code == 404
    assert client.post(base + "/publish", headers=admin).status_code == 200
    check_title("Сад")
    assert (
        client.delete("/api/i18n/content/post/garden/translations/ru", headers=admin).status_code
        == 204
    )
    check_title("garden")


def test_navigation_orders_legacy_missing_dates_and_simultaneous_publications(api):
    # Mixed rows may have equal effective dates but different creation dates.
    client, _ = api
    base = datetime(2026, 1, 1, tzinfo=UTC)
    # In expected order. Negative offsets distinguish creation time from release time.
    rows = [
        ("recent", -3, 1),
        ("a", 0, 0),
        ("b", 0, None),
        ("bb", 0, None),
        ("c", 0, 0),
        ("before", -1, 0),
        ("old", -1, None),
    ]

    async def seed():
        async with get_session_context() as session:
            owner = await session.scalar(select(User.id))
            for key, created, published in rows:
                session.add(
                    Content(
                        id=key,
                        content_type_id="post",
                        slug=key,
                        status="published",
                        fields={"title": key, "tags": "same-date"},
                        created_by=owner,
                        updated_by=owner,
                        created_at=base + timedelta(minutes=created),
                        published_at=(
                            base + timedelta(minutes=published) if published is not None else None
                        ),
                    )
                )
            await session.commit()

    asyncio.run(seed())
    for i, (slug, _, _) in enumerate(rows):
        response = client.get(f"/api/content/post/{slug}/navigation")
        assert response.status_code == 200, response.text
        data = response.json()
        assert (data["newer"] or {}).get("slug") == (rows[i - 1][0] if i else None)
        assert (data["older"] or {}).get("slug") == (rows[i + 1][0] if i + 1 < len(rows) else None)
        assert [card["slug"] for card in data["related"]] == [
            name for name, _, _ in rows if name != slug
        ][:3]


def test_related_matches_beyond_recent_batch_preserve_order_and_translation_visibility(api):
    client, admin = api
    locale = create_locale(client, admin)
    base = datetime(2026, 1, 1, tzinfo=UTC)
    last = _TAG_BATCH + 22

    async def seed():
        async with get_session_context() as session:
            owner = await session.scalar(select(User.id))
            for i in range(last + 1):
                key = f"item-{i}"
                date = base + timedelta(minutes=i)
                # Only old articles match both tags. Ignore perfect matches in
                # drafts and other content types even when they are more recent.
                values = ["park", " park ", "garden"] if i in (0, 2, 3, 4, last) else ["park"]
                session.add(
                    Content(
                        id=key,
                        content_type_id="page" if i == 4 else "post",
                        slug=key,
                        status="draft" if i == 2 else "published",
                        fields={"title": key, "tags": values},
                        created_by=owner,
                        updated_by=owner,
                        created_at=date,
                        published_at=date if i % 2 == 0 else None,
                    )
                )
            await session.flush()
            for i, values, state in [
                (1, "park, garden", "published"),
                (3, "  ", "published"),
                (5, "park, garden", "draft"),
            ]:
                session.add(
                    ContentTranslation(
                        content_id=f"item-{i}",
                        locale_id=locale["id"],
                        fields={"title": f"ru-{i}", "tags": values},
                        status=state,
                    )
                )
            await session.commit()

    async def related(slug, language, expected_queries):
        async with get_session_context() as session:
            connection = (await session.connection()).sync_connection
            statements = []

            def record(conn, cursor, statement, parameters, context, executemany):
                statements.append(statement)

            event.listen(connection, "before_cursor_execute", record)
            try:
                data = await navigation(slug, session, language)
            finally:
                event.remove(connection, "before_cursor_execute", record)
            assert len(statements) == expected_queries
            archive = [stmt for stmt in statements if "content_tag_index" in stmt]
            assert len(archive) == expected_queries - 3
            if archive:
                assert "limit" in archive[0].lower()
                assert "row_number" not in archive[0].lower()
            return [item["fields"]["title"] for item in data["related"]]

    asyncio.run(seed())
    # The third exact match is the oldest article. With no live translation
    # on item-1 the best partial match must come from the recent batch.
    assert asyncio.run(related(f"item-{last}", "ru", 4)) == ["ru-3", "ru-1", "item-0"]
    assert asyncio.run(related(f"item-{last}", "de", 4)) == ["item-3", "item-0", f"item-{last - 1}"]
    # A complete match in the recent batch must not scan the archive.
    assert asyncio.run(related("item-5", "ru", 3)) == [
        f"item-{last}",
        f"item-{last - 1}",
        f"item-{last - 2}",
    ]
