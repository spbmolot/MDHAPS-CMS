"""Public, localized form catalog. Set MDHAPS_FORM_SCALE=1 for the full 10k rehearsal."""

import asyncio
import json
import os
from time import perf_counter

from sqlalchemy import insert, select, update

from app.db.core_models import Content, User
from app.db.models.translation import ContentTranslation, Locale
from app.db.session import get_session_context
from tests.test_forms import LEADS, PUBLIC, create, definition, field, send, stats, visitor

TITLES = {
    "ru": "Проект",
    "en": "Design",
    "fr": "Étude",
    "es": "Proyecto",
    "pt": "Projeto",
    "de": "Entwurf",
    "ja": "設計",
    "zh": "设计",
    "hi": "परियोजना",
    "ar": "تصميم",
}
OPTIONS = PUBLIC + "/options"
STAFF = "staff-00109"


async def seed(size):
    async with get_session_context() as db:
        author = await db.scalar(select(User.id))
        locales = dict((await db.execute(select(Locale.code, Locale.id))).all())
        for code in TITLES:
            if code not in locales:
                locale = Locale(code=code, name=code, native_name=code, is_active=True)
                db.add(locale)
                await db.flush()
                locales[code] = locale.id
        for kind, count in (("service", size), ("specialist", 110)):
            for offset in range(0, count, 500):
                rows = [
                    {
                        "id": f"{kind}-{i}",
                        "content_type_id": kind,
                        "created_by": author,
                        "updated_by": author,
                        "slug": f"{'staff' if kind == 'specialist' else 'service'}-{i:05d}",
                        "status": "published",
                        "fields": {"title": f"Original {i}"}
                        | ({"minimum_weeks": 12, "specialist": STAFF} if kind == "service" else {}),
                    }
                    for i in range(offset, min(offset + 500, count))
                ]
                await db.execute(insert(Content), rows)
                for lang, word in TITLES.items():
                    await db.execute(
                        insert(ContentTranslation),
                        [
                            {
                                "locale_id": locales[lang],
                                "content_id": row["id"],
                                "fields": {"title": f"{word} {row['slug'][-5:]}"},
                                "status": "published",
                                "source_version": 1,
                            }
                            for row in rows
                        ],
                    )
        await db.commit()


def options(client, kind="service", **params):
    result = client.get(OPTIONS, params={"version": 1, "kind": kind, "locale": "ru", **params})
    assert result.status_code == 200, result.text[:200]
    assert result.headers["cache-control"] == "no-store"
    data = result.json()
    assert len(data["options"]) <= 50
    assert data["has_more"] == bool(data["next_cursor"])
    return data


def test_localized_form_catalog(api):
    client, admin = api
    scale = os.environ.get("MDHAPS_FORM_SCALE") == "1"
    size = 10000 if scale else 113
    asyncio.run(seed(size))
    create(api, definition(field("svc", "service"), field("staff", "specialist")))
    last = f"{size-1:05d}"
    slug = "service-" + last
    initial = client.get(PUBLIC, params={"locale": "ru", "service": slug}).json()["fields"]
    assert [item["selected"] for item in initial] == [slug, STAFF]
    assert initial[0]["options"][0]["offer"]["duration"] == "от 12 недель"
    start = perf_counter()
    for item, count in zip(initial, (size, 110), strict=True):
        page = item
        found = set()
        while True:
            assert 1 <= len(page["options"]) <= 50
            for option in page["options"]:
                assert option["value"] not in found
                found.add(option["value"])
            if not page["has_more"]:
                break
            page = options(client, item["type"], cursor=page["next_cursor"])
        assert len(found) == count
    elapsed = perf_counter() - start
    latency = {}
    for lang, word in TITLES.items():
        start = perf_counter()
        hits = options(client, locale=lang, q=f"{word} {last}")["options"]
        latency[lang] = round((perf_counter() - start) * 1000, 1)
        assert [o["value"] for o in hits] == [slug]
        assert hits[0]["label"] == {lang: f"{word} {last}"}
        staff = options(client, "specialist", locale=lang, q=word + " 00109")["options"]
        assert [o["value"] for o in staff] == [STAFF]
    if scale:
        print(
            "CATALOG",
            json.dumps(
                {
                    "services": size,
                    "specialists": 110,
                    "locales": len(TITLES),
                    "page_walk_s": round(elapsed, 3),
                    "service_lookup_ms": latency,
                }
            ),
        )
    assert options(client, q="пРОЕКТ " + last)["options"]
    for term in ("Original", "Design", "%", "_"):
        assert not options(client, q=term)["options"]
    data = visitor(client, locale="ru")
    data.update(
        catalog_version=2,
        values={"svc": slug, "staff": STAFF},
        offers={item["key"]: {"current": item["options"][0]["offer"]["token"]} for item in initial},
    )
    assert send(client, data).status_code == 201
    assert send(client, data).status_code != 201
    assert stats(api)["submissions"] == 1
    saved = client.get(LEADS, headers=admin).json()["items"][0]["fields"]
    assert [f["offer"]["title"] for f in saved] == ["Проект " + last, "Проект 00109"]
    assert "token" not in json.dumps(saved)


def test_catalog_rechecks_specialist_and_hides_drafts(api):
    client, admin = api
    asyncio.run(seed(2))
    create(api, definition(field("staff", "specialist")))
    params = {"version": 1, "kind": "specialist"}
    for extra, code in [
        ({"kind": "service"}, 404),
        ({"version": 2}, 409),
        ({"q": "z" * 101}, 422),
        ({"cursor": "[]"}, 422),
        ({"cursor": r'["\ud800",""]'}, 422),
        ({"selected": "\0"}, 422),
    ]:
        assert client.get(OPTIONS, params=params | extra).status_code == code
    old = options(client, "specialist", q="Проект 00109")["options"][0]["offer"]
    data = visitor(client, locale="ru")
    data.update(catalog_version=2, values={"staff": STAFF})
    assert send(client, data).status_code == 409
    data["offers"] = {"staff": {"current": old["token"]}}

    async def unpublish(model, condition):
        async with get_session_context() as db:
            await db.execute(update(model).where(condition).values(status="draft"))
            await db.commit()

    asyncio.run(unpublish(ContentTranslation, ContentTranslation.content_id == "specialist-109"))
    assert not options(client, "specialist", q="Проект 00109")["options"]
    conflict = send(client, data)
    assert conflict.status_code == 409
    new = conflict.json()["detail"]["option"]["offer"]
    assert (new["previous"]["title"], new["title"]) == ("Проект 00109", "Original 109")
    choice = data["offers"]["staff"]
    choice.update(current=new["token"], confirmed=True)
    assert send(client, data).status_code == 409
    choice.update(previous=old["token"], confirmed=False)
    assert send(client, data).status_code == 409
    choice["confirmed"] = True
    assert send(client, data).status_code == 201
    saved = client.get(LEADS, headers=admin).json()["items"][0]["fields"][0]["offer"]
    assert saved["previous"]["title"] == "Проект 00109" and saved["title"] == "Original 109"
    asyncio.run(unpublish(Content, Content.slug == STAFF))
    assert not options(client, "specialist", q=STAFF)["options"]
    data.update(visitor(client, locale="ru"), values={"staff": STAFF})
    assert send(client, data).status_code == 422


def test_same_service_in_multiple_fields_keeps_each_snapshot(api):
    client, admin = api
    asyncio.run(seed(1))
    create(api, definition(field("first", "service"), field("second", "service")))
    first, second = client.get(PUBLIC, params={"locale": "en"}).json()["fields"]
    data = visitor(client)
    data.update(
        catalog_version=2,
        values={"first": "service-00000", "second": "service-00000"},
        offers={
            item["key"]: {"current": item["options"][0]["offer"]["token"]}
            for item in (first, second)
        },
    )
    assert send(client, data).status_code == 201
    saved = client.get(LEADS, headers=admin).json()["items"][0]["fields"]
    assert [f["offer"]["duration"] for f in saved] == ["From 12 weeks"] * 2
    assert "token" not in json.dumps(saved)


def test_unrepresentable_duration_cannot_be_booked_or_truncated(api):
    client, _ = api
    asyncio.run(seed(2))
    create(api, definition(field("service", "service")))

    async def replace_duration():
        async with get_session_context() as db:
            await db.execute(
                update(Content)
                .where(Content.slug == "service-00000")
                .values(fields={"title": "Long", "duration": "週" * 4000})
            )
            await db.commit()

    asyncio.run(replace_duration())
    form = client.get(PUBLIC, params={"service": "service-00000"}).json()["fields"][0]
    assert not form.get("selected")
    bad, good = form["options"]
    assert bad["unavailable"] and "offer" not in bad and "週" not in str(bad)
    assert good["offer"]["minimum_weeks"] == 12
    data = visitor(client)
    data.update(values={"service": "service-00000"})
    assert send(client, data).status_code == 422
