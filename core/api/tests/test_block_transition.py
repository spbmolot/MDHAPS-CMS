"""The block migration is opt-in, atomic per page and safe to rerun."""

import asyncio
import json

from sqlalchemy import select, update

from app.db.core_models import Content
from app.db.models.content_version import ContentVersion
from app.db.models.translation import ContentTranslation
from app.db.session import get_session_context
from scripts import block_identity
from tests.test_i18n import create_locale
from tests.test_page_builder import example


def test_legacy_page_transition(api, monkeypatch):
    client, headers = api
    request = client.post("/api/content-types/import", headers=headers, json=example("content-types"))
    assert request.status_code == 200, request.text
    source = {"title": "Original", "blocks": [
        {"type": "quote", "title": "Anna", "text": "First", "_design": {"color": "#ff0000"}},
        {"type": "quote", "title": "Olga", "text": "Second", "_design": {"color": "#0000ff"}},
        {"type": "container", "blocks": [{"type": "quote", "title": "Tim", "text": "Third"}]},
    ]}
    translated = {"title": "Confidential title", "blocks": [
        {"type": "container", "blocks": [{"type": "quote", "title": "Тим", "text": "Третий"}]},
        {"type": "quote", "title": "Ольга", "text": "Второй"},
        {"type": "quote", "title": "Анна", "text": "Первый"},
    ]}
    page = client.post("/api/content/page", headers=headers, json={
        "slug": "transition", "fields": source, "status": "published",
    })
    assert page.status_code == 201, page.text
    create_locale(client, headers)
    url = "/api/i18n/content/page/transition/translations"
    variant = client.post(url, headers=headers, json={
        "locale_code": "ru", "fields": translated, "status": "published",
    })
    assert variant.status_code == 201, variant.text
    page_id, translation_id = page.json()["id"], variant.json()["id"]
    monkeypatch.setattr(block_identity, "BATCH_SIZE", 1)

    async def snapshot():
        async with get_session_context() as session:
            found = []
            for model, pk in ((Content, page_id), (ContentTranslation, translation_id)):
                row = (await session.execute(select(
                    model.fields, model.version, model.updated_at,
                ).where(model.id == pk))).one()
                found.append(tuple(row))
            history = (await session.execute(select(ContentVersion.fields).where(
                ContentVersion.content_id == page_id
            ))).scalars().all()
            return *found, history

    async def run(apply=False):
        async with get_session_context() as session:
            result = await block_identity.inspect_blocks(session, apply=apply)
            await session.commit()
            return result

    async def exercise():
        async with get_session_context() as session:
            for model, pk, data in (
                (Content, page_id, source), (ContentTranslation, translation_id, translated)
            ):
                await session.execute(update(model).where(model.id == pk).values(fields=data))
            await session.commit()

        before = await snapshot()
        report = await run()
        assert report["planned"] == 2 and report["updated"] == 0
        assert report["unresolved"] == 2 and report["examples"][0]["paths"] == ["blocks.1", "blocks.2"]
        assert "Confidential" not in json.dumps(report)
        assert await snapshot() == before

        save = block_identity._save

        async def race(session, table, row, fields):
            if table is ContentTranslation.__table__:
                raise block_identity.ConcurrentEdit
            await save(session, table, row, fields)

        with monkeypatch.context() as patch:
            patch.setattr(block_identity, "_save", race)
            failed = await run(True)
            assert failed["updated"] == 0 and failed["conflicts"] == 1
            assert await snapshot() == before

        assert (await run(True))["updated"] == 2
        original, copy, history = await snapshot()
        assert original[1:] == before[0][1:] and copy[1:] == before[1][1:]
        assert history == before[2]
        blocks, rows = original[0]["blocks"], copy[0]["blocks"]
        assert rows[0]["_block_id"] == blocks[2]["_block_id"]
        assert rows[0]["blocks"][0]["_block_id"] == blocks[2]["blocks"][0]["_block_id"]
        assert "_block_id" not in rows[1] and "_block_id" not in rows[2]
        repeat = await run(True)
        assert repeat["planned"] == repeat["updated"] == 0 and repeat["unresolved"] == 2
        assert await snapshot() == (original, copy, history)

        async with get_session_context() as session:
            await session.execute(update(ContentTranslation).where(
                ContentTranslation.id == translation_id
            ).values(fields={"blocks": [{"type": "quote", "_block_id": "bad"}]}))
            await session.commit()
        broken = await snapshot()
        assert (await run(True))["invalid"] == 1
        assert await snapshot() == broken

    asyncio.run(exercise())
