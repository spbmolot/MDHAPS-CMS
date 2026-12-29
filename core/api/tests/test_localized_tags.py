"""A localized tag link must find the cards on which that tag is shown."""

import asyncio
from datetime import timedelta

from sqlalchemy import event

from app.config import get_settings
from app.core.datetimes import utc_now
from app.db.core_models import Content
from app.db.models.translation import ContentTranslation
from app.db.session import get_engine, get_session_context
from tests.test_i18n import create_locale, create_post, create_translation


def listing(client, tag, locale="ru", headers=None, **params):
    params["tag"] = tag
    if locale:
        params["locale"] = locale
    response = client.get("/api/content/post", headers=headers or {}, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_only_active_published_tags_replace_source_tags(api):
    client, headers = api
    create_locale(client, headers)
    for slug in ("translated", "missing", "draft-translation", "draft-source", "blank"):
        create_post(
            client,
            headers,
            slug,
            "draft" if slug == "draft-source" else "published",
            {"title": "Story", "body": "Text", "tags": "art, news"},
        )
        if slug != "missing":
            create_translation(
                client,
                headers,
                slug,
                "ru",
                "draft" if slug == "draft-translation" else "published",
                {"tags": "   " if slug == "blank" else "новости, искусство"},
            )

    [card] = listing(client, "искусство")["items"]
    assert card["slug"] == "translated" and card["fields"]["tags"] == "новости, искусство"
    assert {item["slug"] for item in listing(client, "art")["items"]} == {
        "missing",
        "draft-translation",
        "blank",
    }
    assert listing(client, "art", headers=headers)["total"] == 4
    assert listing(client, "искусство", headers=headers)["total"] == 1
    assert listing(client, "art", locale=None)["total"] == 4
    assert listing(client, "art", locale="xx")["total"] == 4
    response = client.put("/api/i18n/locales/ru", headers=headers, json={"is_active": False})
    assert response.status_code == 200, response.text
    assert listing(client, "art")["total"] == 4
    assert listing(client, "искусство")["total"] == 0


def test_localized_tag_pagination_with_mixed_legacy_arrays_and_csv(api):
    client, headers = api
    locale = create_locale(client, headers)
    author = create_post(client, headers, status="draft")["created_by"]

    async def seed():
        now = utc_now()
        async with get_session_context() as session:
            # Legacy arrays can contain a comma inside a single tag.
            for i, (original, translated) in enumerate(
                [
                    (["C++"], "C+++, art"),
                    ("art", [" C++ ", "a,b"]),
                    (["art"], "misc,  C++  , dev"),
                    ([" C++ "], []),
                    ("C++", None),
                ]
            ):
                post = Content(
                    content_type_id="post",
                    slug=f"post-{i}",
                    status="published",
                    created_by=author,
                    updated_by=author,
                    created_at=now - timedelta(seconds=i),
                    fields={"tags": original},
                )
                post.translations.append(
                    ContentTranslation(
                        locale_id=locale["id"], status="published", fields={"tags": translated}
                    )
                )
                session.add(post)
            await session.commit()

    asyncio.run(seed())
    for page in (1, 2, 3, 4):
        result = listing(client, "C++", page=page, limit=1)
        assert (result["total"], result["pages"]) == (4, 4)
        assert [item["slug"] for item in result["items"]] == [f"post-{page}"]
    past_end = listing(client, "C++", page=5, limit=1)
    assert past_end["items"] == [] and past_end["total"] == 4 and past_end["pages"] == 4
    assert listing(client, "c++")["total"] == 0
    assert listing(client, "a,b")["total"] == 1
    assert listing(client, "a")["total"] == 0


def test_catalog_page_and_count_share_the_tag_query_and_do_not_fetch_authors(api):
    client, headers = api
    create_locale(client, headers)
    create_post(client, headers, "translated")
    create_translation(client, headers, "translated", "ru", "published", {"tags": "news, art"})
    engine = get_engine(get_settings()).sync_engine
    queries = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        queries.append(" ".join(statement.lower().split()))

    event.listen(engine, "before_cursor_execute", capture)
    try:
        data = listing(client, "news")
    finally:
        event.remove(engine, "before_cursor_execute", capture)
    assert data["total"] == 1 and data["items"][0]["slug"] == "translated"
    assert len([s for s in queries if " from content " in s]) == 1
    assert not any(" from users " in s for s in queries)


def test_tag_index_follows_writes_rollbacks_and_translation_visibility(api):
    from sqlalchemy import delete, select, update

    from app.db.tag_index import tag_index

    client, headers = api
    locale = create_locale(client, headers)
    article = create_post(client, headers, "story", fields={"title": "Test", "body": "X", "tags": "blue"})
    key = article["id"]

    async def edit():
        async with get_session_context() as session:
            rows = select(tag_index.c.locale_id, tag_index.c.tag).order_by(tag_index.c.tag)
            session.add(
                ContentTranslation(
                    content_id=key,
                    locale_id=locale["id"],
                    status="published",
                    fields={"tags": ["\u3000сад\u3000", "сад", "a,b"]},
                )
            )
            await session.flush()
            assert (await session.execute(rows)).all() == [
                (locale["id"], "a,b"),
                ("", "blue"),
                (locale["id"], "сад"),
            ]
            await session.commit()
            await session.execute(
                update(ContentTranslation).where(ContentTranslation.content_id == key).values(status="draft")
            )
            assert (await session.execute(rows)).all() == [("", "blue")]
            await session.rollback()
            assert len((await session.execute(rows)).all()) == 3
            await session.execute(delete(ContentTranslation).where(ContentTranslation.content_id == key))
            await session.execute(
                update(Content).where(Content.id == key).values(fields={"tags": '\t red , red, x"y, z\\b '})
            )
            assert (await session.execute(rows)).all() == [("", "red"), ("", 'x"y'), ("", "z\\b")]
            await session.execute(delete(Content).where(Content.id == key))
            assert (await session.execute(rows)).all() == []
            await session.rollback()

    asyncio.run(edit())
    assert listing(client, "сад")["total"] == 1
    assert listing(client, "blue")["total"] == 0
