"""Regression coverage for shared durations, text completion and translated overrides."""

import asyncio
import json

import pytest
from sqlalchemy import select, update

from app.db.models.translation import ContentTranslation
from app.db.session import get_session_context
from app.services.content_types import validate_content_fields
from app.services.studio import week_label
from app.services.translation_state import retained_numbers, translation_progress
from scripts import translation_quality
from tests.test_content_types import create_type
from tests.test_editorial import act, state
from tests.test_i18n import create_locale, create_post, create_translation, translation_url
from tests.test_studio_shared import STUDIO
from tests.test_translation_center import CENTER, matrix


@pytest.mark.parametrize("locale", ["en", "ru", "fr", "es", "pt", "de", "ar", "zh", "ja", "hi"])
def test_localized_unit_and_number(locale):
    source = {"minimum_weeks": 12}
    updated = {"minimum_weeks": 16}
    translation = {"blocks": [{"summary": week_label(12, locale)}]}
    assert retained_numbers(source, updated, translation, ("minimum_weeks",)) == ["blocks.0.summary"]
    assert not retained_numbers(source, updated, {"summary": "112 weeks, 12 days"}, ("minimum_weeks",))
    assert not retained_numbers(source, source, translation, ("minimum_weeks",))


def studio(c, h):
    schema = json.loads((STUDIO / "site.json").read_text("utf8"))["types"]["service"]
    create_type(c, h, {"name": "service", **schema})
    fields = {"title": "Дом", "summary": "Проект", "specialist": "vera", "minimum_weeks": 12}
    response = c.post("/api/content/service", headers=h, json={
        "slug": "house", "fields": fields, "status": "published"
    })
    assert response.status_code == 201, response.text
    return fields


def test_only_translations_with_repeated_old_weeks_need_review(api):
    c, h = api
    studio(c, h)
    url = "/api/i18n/content/service/house/translations"
    phrases = {
        "en": "House design from 12 weeks",
        "fr": "<b>12</b>&nbsp;semaines",
        "ar": "١٢ أسبوعًا",
        "ru": "от 12 недель",
        "hi": "१२ सप्ताह",
        "ja": "12週間から",
        "zh": "12周起",
        "de": "12 Tage",
        "es": "112 semanas",
        "pt": "Projeto",
    }
    for code, summary in phrases.items():
        create_locale(c, h, code, code, code)
        created = c.post(url, headers=h, json={
            "locale_code": code, "fields": {"summary": summary}, "status": "published",
        })
        assert created.status_code == 201, created.text
    assert not matrix(c, h)["counts"]["stale"]
    assert c.put("/api/content/service/house", headers=h, json={
        "fields": {"minimum_weeks": 16}
    }).is_success
    result = matrix(c, h, state="stale")
    assert result["counts"]["stale"] == 7
    cells = result["items"][0]["translations"]
    assert {k for k, v in cells.items() if v["state"] == "published"} == {"de", "es", "pt"}
    assert c.get(CENTER + "/service/house/en", headers=h).json()["changes"] == [{
        "path": "summary", "before": 12, "after": 16,
        "kind": "changed", "translated": phrases["en"],
    }]
    assert not c.get(CENTER + "/service/house/de", headers=h).json()["changes"]
    for payload in [{"status": "published"}, {"fields": {"summary": phrases["en"]}}]:
        response = c.put(url + "/en", headers=h, json=payload)
        assert response.status_code == 422
        assert response.json()["detail"]["fields"] == ["summary"]
    assert c.put(url + "/en", headers=h, json={
        "fields": {"summary": "House design from 16 weeks"}
    }).is_success
    assert c.put(url + "/fr", headers=h, json={
        "fields": {"summary": phrases["fr"]}, "expected_source_version": 2, "confirm_numbers": True
    }).is_success
    assert matrix(c, h)["counts"]["stale"] == 5


def test_new_working_translation_cannot_silently_repeat_old_shared_weeks(api):
    c, h = api
    fields = studio(c, h)
    create_locale(c, h)
    url = "/api/editorial/service/house"

    def action(name, **options):
        view = c.get(url, headers=h).json()
        revision = view["latest"] or {}
        return c.post(url, headers=h, json={
            "action": name, "expected_id": revision.get("id"), "expected_lock": revision.get("lock"),
            "base_version": view["base_version"], **options,
        })

    assert action("save", fields={**fields, "minimum_weeks": 16}).is_success
    assert action("save", locale="ru", fields={"summary": "от 12 недель"}).is_success
    blocked = action("submit")
    assert blocked.status_code == 422
    assert blocked.json()["detail"]["fields"] == ["summary"]
    check = blocked.json()["detail"]["checks"][0]
    assert check["before"] == 12 and check["after"] == 16
    assert action("submit", number_confirmations=[check["numbers"][0]["id"]]).is_success
    assert action("approve").is_success
    assert action("publish").is_success


def test_text_completion_in_nested_fields():
    schema = {"fields": [
        {"name": "title", "type": "text"},
        {"name": "cover", "type": "image"},
        {"name": "caption", "type": "text", "shared": True},
        {"name": "box", "type": "object", "children": [{"name": "text", "type": "richtext"}]},
        {"name": "blocks", "type": "blocks", "block_types": [{
            "name": "quote", "children": [{"name": "body", "type": "textarea"}]
        }]},
        {"name": "items", "type": "array", "item": {"type": "text"}},
    ]}
    original = {
        "title": "News", "cover": "/x.jpg", "caption": "Shared",
        "box": {"text": "<p>Body</p>"}, "blocks": [{"type": "quote", "body": "Quote"}],
        "items": ["First"],
    }
    assert translation_progress(schema, original, original.copy()) == 0
    values = {
        "title": " Новости ", "box": {"text": "<p>&nbsp;</p>"},
        "blocks": [{"type": "quote", "body": "Цитата"}], "items": ["First"],
    }
    assert translation_progress(schema, original, values) == 50
    assert translation_progress(schema, original, values, published=True) == 75
    assert translation_progress(schema, {"title": "X", "cover": "/x.jpg"}, {"title": "N"}) == 100


def test_progress_comes_from_content_and_status_not_request(api):
    c, h = api
    create_locale(c, h)
    create_post(c, h)
    copied = create_translation(c, h, "hello", "ru", fields={"title": "Hello", "body": "Text"})
    assert copied["progress"] == 0
    url = translation_url("hello", "ru")
    for payload, expected in [
        ({"progress": 100}, 0),
        ({"fields": {"title": "", "body": "  "}}, 0),
        ({"fields": {"title": "Hello", "body": "Статья"}}, 50),
        ({"status": "published"}, 100),
    ]:
        updated = c.put(url, headers=h, json=payload)
        assert updated.status_code == 200, updated.text
        assert updated.json()["progress"] == expected
        assert c.get(url, headers=h).json()["progress"] == expected
        assert c.get(url[:-3], headers=h).json()["items"][0]["progress"] == expected


@pytest.mark.parametrize("kind,value", [
    ("text", {}), ("richtext", []), ("textarea", 123), ("number", True),
    ("boolean", 0), ("select", "bad"), ("date", "2027-02-29"), ("datetime", "invalid"),
    ("relation", {}), ("file", 1), ("image", []),
])
def test_supplied_scalars_use_the_source_contract(kind, value):
    field = {"name": "value", "type": kind, "required": True}
    if kind == "select":
        field["options"] = ["good"]
    schema = {"fields": [field]}
    assert not validate_content_fields(schema, {}, translation=True)[1]
    _, errors = validate_content_fields(schema, {"value": value}, translation=True)
    assert errors and errors[0]["field"] == "value"


def test_validation_in_direct_and_editorial_writes(api):
    c, h = api
    create_locale(c, h)
    create_post(c, h)
    url = translation_url("hello", "ru")
    malformed = {"title": {"nested": "invalid"}}
    assert c.post(url[:-3], headers=h, json={
        "locale_code": "ru", "fields": malformed,
    }).status_code == 422
    act(c, h, "save", 422, locale="ru", fields=malformed)
    assert state(c, h)["revision"] is None
    created = create_translation(c, h, "hello", "ru", fields={"tags": ["tag"]})
    for values in [malformed, {"tags": [{"nested": "invalid"}]}]:
        assert c.put(url, headers=h, json={
            "fields": values, "status": "published",
        }).status_code == 422
    assert c.get(url, headers=h).json()["version"] == created["version"]


def test_existing_rows_report_and_recalculation(api, monkeypatch):
    c, h = api
    create_post(c, h)
    ids = []
    for locale in ("fr", "de", "en"):
        create_locale(c, h, locale)
        row = create_translation(c, h, "hello", locale, fields={"title": "Private translation"})
        ids.append(row["id"])
    monkeypatch.setattr(translation_quality, "BATCH_SIZE", 1)

    async def exercise():
        t = ContentTranslation
        async with get_session_context() as session:
            await session.execute(update(t).values(progress=100))
            await session.execute(update(t).where(t.id == ids[0]).values(fields={"title": {"bad": 2}}))
            await session.commit()

        async def snapshot():
            async with get_session_context() as session:
                rows = await session.execute(select(t.id, t.progress, t.version, t.updated_at, t.fields))
                return {row.id: tuple(row)[1:] for row in rows}

        before = await snapshot()
        async with get_session_context() as session:
            report = await translation_quality.inspect_translations(session)
            assert report["scanned"] == 3 and report["invalid"] == 1
            assert report["outdated"] == 2 and report["updated"] == 0
            assert "Private translation" not in json.dumps(report)
            assert "bad" not in json.dumps(report)
            await session.commit()
        assert await snapshot() == before

        replace = translation_quality._replace_percentage

        async def concurrent_edit(session, row, percentage):
            if row.id == ids[2]:
                await session.execute(update(t).where(t.id == row.id).values(
                    fields={"title": "Edited"}, version=t.version + 1, progress=12,
                ))
            return await replace(session, row, percentage)

        monkeypatch.setattr(translation_quality, "_replace_percentage", concurrent_edit)
        async with get_session_context() as session:
            report = await translation_quality.inspect_translations(session, apply=True)
            assert report["updated"] == 1 and report["conflicts"] == 1
        after = await snapshot()
        assert after[ids[0]] == before[ids[0]]
        assert after[ids[1]] == (50, *before[ids[1]][1:])
        assert after[ids[2]][0] == 12 and after[ids[2]][-1] == {"title": "Edited"}

    asyncio.run(exercise())
    blocked = c.put(translation_url("hello", "fr"), headers=h, json={"status": "published"})
    assert blocked.status_code == 422
