"""A translated page owns its own order; section links outlive moves."""

import asyncio
import json
from copy import deepcopy

from sqlalchemy import text, update

from app.db.models.content_version import ContentVersion
from app.db.session import get_session_context
from app.services.translation_state import (
    retained_numbers,
    same_translation_fields,
    translation_cells,
    translation_changes,
    translation_fields,
    translation_progress,
    version_differences,
)
from tests import test_page_builder
from tests.test_container_blocks import container, schema
from tests.test_i18n import create_locale
from tests.test_translation_center import CENTER, matrix

builder = test_page_builder.builder
A = "a" * 32
B = "b" * 32
C = "c" * 32
D = "d" * 32


def quote(uid, text):
    return {"type": "quote", "_block_id": uid, "text": text}


def columns(*children):
    return {**container(*children), "_block_id": C}


def page(*blocks):
    return {"blocks": list(blocks)}


def test_position_edits_and_legacy_diff_are_separate():
    old = page(quote(A, "One"), quote(B, "Two"))
    new = page(quote(B, "Second"), quote(A, "One"))
    changes = list(version_differences(old, new, []))
    assert [(c["old"], c["new"]) for c in changes if c.get("change") == "position"] == [
        ("blocks.1", "blocks.0"), ("blocks.0", "blocks.1"),
    ]
    assert [c for c in changes if c.get("change") is None] == [
        {"path": ["blocks", 0, "text"], "kind": "replace", "old": "Two", "new": "Second"},
    ]
    legacy = translation_fields(old)
    assert list(version_differences(legacy, old, [])) == []
    assert list(version_differences(old, legacy, [])) == []
    # Inserting a new section does not explicitly move its siblings.
    extra = quote(D, "Other")
    assert list(version_differences(old, page(extra, *old["blocks"]), [])) == [
        {"path": ["blocks", 0], "kind": "add", "new": extra}
    ]
    for key in ["items", "tags"]:
        first = {key: [{"type": "tag", "value": "a"}, {"type": "tag", "value": "b"}]}
        last = {key: list(reversed(first[key]))}
        assert not same_translation_fields(first, last)
        assert [d["path"] for d in version_differences(first, last, [])] == [
            [key, 0, "value"], [key, 1, "value"]
        ]


def test_moving_to_another_column_keeps_progress_and_number_checks_on_target():
    original = page(columns(quote(A, "12 hours")), quote(B, "Another"))
    moved = page(columns(quote(B, "Another")), quote(A, "12 hours"))
    current = page(columns(quote(B, "Another")), quote(A, "16 hours"))
    translation = page(quote(D, "Local 12"), quote(B, "Another"), columns(quote(A, "12 horas")))
    assert same_translation_fields(original, moved)
    assert not same_translation_fields(moved, current)
    assert not list(translation_changes(original, moved, translation, ()))
    assert translation_progress(schema(), original, translation) == 50
    assert translation_progress(schema(), moved, translation) == 50
    assert list(translation_changes(original, current, translation, ())) == [{
        "path": ["blocks", 2, "blocks", 0, "text"], "kind": "replace",
        "old": "12 hours", "new": "16 hours", "translated": "12 horas",
    }]
    assert retained_numbers(original, current, translation) == ["blocks.2.blocks.0.text"]
    translation["blocks"][2]["blocks"][0]["text"] = "16 horas"
    assert not retained_numbers(original, current, translation)


def test_editing_a_section_inside_a_new_wrapper_does_not_hide_an_old_number():
    old = page(quote(A, "12 hours"), quote(B, "Other"))
    updated = page(columns(quote(A, "16 hours")), quote(B, "Other"))
    target = page(quote(B, "Otra"), quote(A, "12 horas"))
    assert retained_numbers(old, updated, target) == ["blocks.1.text"]
    changes = list(version_differences(old, updated, []))
    assert [diff["kind"] for diff in changes] == ["add", "replace", "replace"]
    assert changes[1]["change"] == "position"
    assert changes[2]["path"] == ["blocks", 0, "blocks", 0, "text"]
    assert changes[2]["new"] == "16 hours"


def test_legacy_identical_types_do_not_guess_the_translated_position():
    source = page(quote(A, "12 hours"), quote(B, "Two"))
    target = translation_fields(page(quote(B, "Dos"), quote(A, "12 horas")))
    assert translation_progress(schema(), source, target) == 0
    current = page(quote(A, "16 hours"), quote(B, "Two"))
    assert not retained_numbers(source, current, target)
    assert list(translation_changes(source, current, target, ()))[0]["translated"] is None
    # One explicit link leaves only one candidate to resolve.
    target["blocks"][0]["_block_id"] = B
    assert translation_progress(schema(), source, target) == 100
    assert retained_numbers(source, current, target) == ["blocks.1.text"]
    # A local variant with its own ID cannot be used as a translation.
    target["blocks"][1]["_block_id"] = D
    assert translation_progress(schema(), source, target) == 50
    assert not retained_numbers(source, current, target)


def test_freshness_and_comparison_agree_after_reorder_and_legacy_adoption(builder):
    def captioned(uid, text):
        return {**quote(uid, text), "title": "Author"}

    client, headers, _ = builder
    create_locale(client, headers)
    url = "/api/content/page/open-studio"
    tr = "/api/i18n/content/page/open-studio/translations"
    detail = CENTER + "/page/open-studio/ru"
    original = page(captioned(A, "12 hours"), captioned(B, "Two"))
    response = client.put(url, headers=headers, json={"fields": original})
    assert response.is_success, response.text
    baseline = response.json()
    assert client.post(tr, headers=headers, json={
        "locale_code": "ru",
        "fields": page(captioned(A, "12 часов"), captioned(B, "Два")),
    }).status_code == 201
    moved = page(captioned(B, "Two"), {**captioned(A, "12 hours"), "_design": {"padX": 10}})
    assert client.put(url, headers=headers, json={"fields": moved}).is_success
    assert matrix(client, headers, locale="ru")["counts"]["draft"] == 1
    assert not client.get(detail, headers=headers).json()["changes"]
    nested = page(columns(captioned(B, "Two")), captioned(A, "12 hours"))
    assert client.put(url, headers=headers, json={"fields": nested}).is_success
    # The addition of the container itself is a real new section.
    assert matrix(client, headers, locale="ru")["counts"]["stale"] == 1
    changed = page(captioned(B, "Two"), captioned(A, "16 hours"))
    assert client.put(url, headers=headers, json={"fields": changed}).is_success
    assert matrix(client, headers, locale="ru")["counts"]["stale"] == 1
    assert client.get(detail, headers=headers).json()["changes"] == [{
        "kind": "changed", "path": "blocks.0.text", "before": "12 hours",
        "after": "16 hours", "translated": "12 часов",
    }]

    async def earlier_snapshot():
        legacy = translation_fields(deepcopy(baseline["fields"]))
        async with get_session_context() as session:
            await session.execute(
                update(ContentVersion).where(
                    ContentVersion.content_id == baseline["id"],
                    ContentVersion.version == baseline["version"],
                ).values(fields=legacy)
            )
            await session.commit()

    asyncio.run(earlier_snapshot())
    assert client.put(url, headers=headers, json={"fields": moved}).is_success
    assert matrix(client, headers, locale="ru")["counts"]["draft"] == 1
    assert not client.get(detail, headers=headers).json()["changes"]


def test_database_and_editor_agree_on_id_changes_moves_and_real_edits(api):
    before = page(columns(quote(A, "One")), quote(B, "Two"))
    moved = page(columns(quote(B, "Two")), quote(A, "One"))
    swapped = page(columns(quote(A, "Two")), quote(B, "One"))
    changed = page(columns(quote(B, "Edited")), quote(A, "One"))
    legacy = translation_fields(before)
    partial = deepcopy(before)
    del partial["blocks"][0]["blocks"][0]["_block_id"]
    ordinary = [{"type": "tag", "text": "A"}, {"type": "tag", "text": "B"}]
    checks = [
        (before, legacy, True), (legacy, before, True),
        (partial, before, True), (before, partial, True),
        (before, moved, True), (moved, before, True),
        (before, swapped, False), (before, changed, False),
        (before, page(columns(quote(A, "One")), quote(D, "Two")), False),
        ({"items": ordinary}, {"items": list(reversed(ordinary))}, False),
    ]

    async def check():
        async with get_session_context() as session:
            # Install the connection-local helper on SQLite, as in the overview.
            await translation_cells(session)
            sql = (
                "SELECT mdhaps_same_fields(:old, :new, '[]', '{}')"
                if session.get_bind().dialect.name == "sqlite"
                else "SELECT mdhaps_same_translation(CAST(:old AS jsonb), CAST(:new AS jsonb))"
            )
            for old, new, expected in checks:
                assert same_translation_fields(old, new) is expected
                state = await session.scalar(
                    text(sql), {"old": json.dumps(old), "new": json.dumps(new)}
                )
                assert state == expected, (old, new)

    asyncio.run(check())
