"""Stable block identity in old clients, published pages and review workflows."""

from copy import deepcopy

import pytest
from pydantic import ValidationError

from app.services.block_identity import assign_block_ids, match_blocks, resume_fields
from app.services.content_types import validate_content_fields, validate_type_definition
from app.services.publication import prepare_fields_for_write
from tests import test_page_builder
from tests.test_container_blocks import QUOTE, container, schema
from tests.test_editorial import body
from tests.test_i18n import create_locale

builder = test_page_builder.builder
LIVE = "/api/content/page/open-studio"
TR = "/api/i18n/content/page/open-studio/translations"
WORK = "/api/editorial/page/open-studio"
A = "a" * 32
B = "b" * 32


def quote(text, token=None):
    row = {**QUOTE, "text": text}
    if token is not None:
        row["_block_id"] = token
    return row


def test_match_prefers_ids_then_unique_content_then_single_remaining_kind():
    source = [quote("A", A), quote("B", B)]
    # A local section must never take an original's style by position.
    assert match_blocks(source, [quote("A", B), quote("B", A)]) == {0: 1, 1: 0}
    assert match_blocks(source, [quote("A", "c" * 32)]) == {}
    assert match_blocks(source, [quote("А"), quote("Б")]) == {}
    assert match_blocks(source, [quote("B"), quote("А")]) == {0: 1, 1: 0}
    assert match_blocks(source, [quote("B", B), quote("А")]) == {0: 1, 1: 0}
    assert match_blocks(source, [quote("B"), quote("B")]) == {}
    source[0]["_design"] = {"color": "#000000"}
    assert match_blocks(source, [dict(reversed(list(quote("A").items())))]) == {0: 0}
    assert match_blocks(source, [{"type": "text", "_block_id": A}]) == {}


def test_migration_is_nonmutating_idempotent_and_reports_ambiguous_descendants():
    original = {"blocks": [container(quote("A")), container(quote("B"))]}
    translated = {"blocks": [container(quote("А")), container(quote("Б"))]}
    before = deepcopy(original)
    source, pending = assign_block_ids(schema(), original)
    assert before == original and not pending
    assert test_page_builder.without_generated_ids(source) == original
    assert assign_block_ids(schema(), source) == (source, [])
    updated, pending = assign_block_ids(schema(), translated, source=source)
    assert updated == translated
    assert pending == ["blocks.0", "blocks.0.blocks.0", "blocks.1", "blocks.1.blocks.0"]
    translated["blocks"][0]["_block_id"] = source["blocks"][1]["_block_id"]
    updated, pending = assign_block_ids(schema(), translated, source=source)
    assert not pending
    assert test_page_builder.without_generated_ids(updated)["blocks"][0]["blocks"][0]["text"] == "А"
    for parent, target in zip(source["blocks"], updated["blocks"][::-1], strict=True):
        assert target["_block_id"] == parent["_block_id"]
        assert target["blocks"][0]["_block_id"] == parent["blocks"][0]["_block_id"]
    # A translator cannot create links on an old source without an explicit source write.
    assert assign_block_ids(schema(), {"blocks": [quote("Б")]}, source={"blocks": [quote("B")]}) == (
        {"blocks": [quote("Б")]}, ["blocks.0"]
    )


def test_legacy_restore_preserves_distinct_designs_only_within_the_same_document():
    definition = schema()
    red = {**quote("Same"), "_design": {"color": "#ff0000"}}
    blue = {**quote("Same"), "_design": {"color": "#0000ff"}}
    source = {"title": "Old", "blocks": [container(red, blue)]}
    live = prepare_fields_for_write(definition, source)
    # Restoring an old snapshot after adding IDs must preserve established translation links.
    reversed_snapshot = {"title": "Old", "blocks": [container(blue, red)]}
    restored = prepare_fields_for_write(definition, reversed_snapshot, previous=live)
    assert restored["blocks"][0]["_block_id"] == live["blocks"][0]["_block_id"]
    assert restored["blocks"][0]["blocks"] == live["blocks"][0]["blocks"][::-1]
    # A different language must never use layout as evidence for identity.
    linked, pending = assign_block_ids(definition, reversed_snapshot, source=live)
    assert pending == ["blocks.0.blocks.0", "blocks.0.blocks.1"]
    assert linked["blocks"][0]["blocks"] == [blue, red]


def test_translation_replacement_uses_exact_source_before_previous_singleton():
    definition = schema()
    source = prepare_fields_for_write(
        definition, {"title": "Source", "blocks": [container(quote("X", A), quote("Y", B))]}
    )

    def translated(text):
        return {"blocks": [container(quote(text))]}

    previous = prepare_fields_for_write(definition, translated("X"), source=source)
    assert previous["blocks"][0]["blocks"][0]["_block_id"] == A
    replacement = prepare_fields_for_write(
        definition, translated("Y"), previous=previous, source=source
    )
    assert replacement["blocks"][0]["blocks"][0]["_block_id"] == B
    # The previous version containing one translated quote does not disambiguate
    # two remaining candidates with different texts in the source.
    unresolved, pending = assign_block_ids(
        definition, translated("Новый текст"), previous=previous, source=source
    )
    assert pending == ["blocks.0.blocks.0"]
    assert "_block_id" not in unresolved["blocks"][0]["blocks"][0]


def test_parent_changes_keep_explicit_links_and_local_ids_cannot_be_reused():
    source = {"blocks": [container(quote("A", A)), container(quote("B", B))]}
    source, _ = assign_block_ids(schema(), source)
    first, second = deepcopy(source["blocks"])
    first["blocks"][0] = quote("Б", B)
    second["blocks"][0] = quote("А", A)
    data = {"blocks": [first, second]}
    result, pending = assign_block_ids(schema(), data, source=source)
    assert result == data and not pending
    # The child moved, so its ID is already claimed even outside the original parent.
    first["blocks"].append(quote("Локальная"))
    result, pending = assign_block_ids(schema(), data, source=source)
    assert pending == ["blocks.0.blocks.1"]
    assert "_block_id" not in result["blocks"][0]["blocks"][1]


def test_assignment_does_not_touch_unrelated_json_and_walks_declared_object_arrays():
    blocks = schema()["fields"][-1]
    definition = {"fields": [
        {"type": "array", "name": "rows", "item": {"children": [
            {"type": "object", "name": "box", "children": [blocks]}
        ]}}
    ]}
    data = {"legacy": {"blocks": [quote("legacy")]}, "rows": [{"box": {"blocks": [quote("A")]}}]}
    result, _ = assign_block_ids(definition, data)
    assert result["legacy"] == data["legacy"]
    assert len(result["rows"][0]["box"]["blocks"][0]["_block_id"]) == 32
    assert resume_fields(definition, data, result) == data
    assert resume_fields(definition, result, result) == result


@pytest.mark.parametrize("value", [False, 12, [], {}, None, "ABC", "A" * 32, "a" * 33, "0" * 31])
def test_bad_ids_are_rejected_in_translations_and_originals(value):
    data = {"title": "Test", "blocks": [container({**QUOTE, "_block_id": value})]}
    for translated in (False, True):
        _, errors = validate_content_fields(schema(), data, translation=translated)
        assert [e["field"] for e in errors] == ["blocks.0.blocks.0._block_id"]


def test_reserved_field_and_document_wide_uniqueness():
    data = {"title": "Test", "blocks": [container(quote("A", A)), quote("B", A)]}
    _, errors = validate_content_fields(schema(), data)
    assert [e["field"] for e in errors] == ["blocks.1._block_id"]
    definition = schema()
    definition["fields"][-1]["block_types"][0]["children"].append(
        {"name": "_block_id", "type": "text", "label": "Reserved"}
    )
    with pytest.raises((ValueError, ValidationError), match="_block_id"):
        validate_type_definition("page", definition)


def test_api_reorders_legacy_payload_and_preserves_explicit_translation_and_rollback(builder):
    client, headers, page = builder
    create_locale(client, headers)
    rows = [quote("A"), quote("B")]
    res = client.put(LIVE, headers=headers, json={"fields": {"blocks": rows}})
    assert res.is_success, res.text
    first, second = res.json()["fields"]["blocks"]
    token1, token2 = first["_block_id"], second["_block_id"]
    assert token1 != token2
    moved = client.put(LIVE, headers=headers, json={"fields": {"blocks": rows[::-1]}})
    assert moved.json()["fields"]["blocks"] == [second, first]
    draft = client.post(TR, headers=headers, json={
        "locale_code": "ru", "fields": {"blocks": [quote("А"), quote("Б")]}
    })
    # Equal types and distinct localized text do not imply positional correspondence.
    assert draft.json()["fields"]["blocks"] == [quote("А"), quote("Б")]
    linked = [quote("А", token1), quote("Б", token2)]
    saved = client.put(TR + "/ru", headers=headers, json={
        "fields": {"blocks": linked}, "status": "published"
    })
    assert saved.is_success and saved.json()["fields"]["blocks"] == linked
    bad = {"blocks": [first, container(first)]}
    for path in (LIVE, TR + "/ru"):
        error = client.put(path, headers=headers, json={"fields": bad})
        assert error.status_code == 422, error.text
        assert error.json()["detail"][0]["field"] == "blocks.1.blocks.0._block_id"
    wrong_kind = {"type": "text", "_block_id": token1, "body": "<p>Test</p>"}
    assert client.put(TR + "/ru", headers=headers, json={"fields": {"blocks": [wrong_kind]}}).status_code == 422
    assert client.post(LIVE + "/versions/2/restore", headers=headers).is_success
    assert client.get(LIVE).json()["fields"]["blocks"] == [first, second]
    assert client.get(TR + "/ru").json()["fields"]["blocks"] == linked
    assert client.get(LIVE + "/versions/1", headers=headers).json()["fields"] == page["fields"]


def test_editorial_draft_preview_publication_undo_and_comparison_share_ids(builder):
    client, headers, page = builder
    create_locale(client, headers)

    def change(action, **kwargs):
        state = client.get(WORK, headers=headers).json()
        response = client.post(WORK, headers=headers, json=body(state, action, **kwargs))
        assert response.status_code == 200, response.text
        return response.json()

    change("save", fields={"title": "Test", "blocks": [container(quote("A"), quote("B"))]})
    fields = client.get(WORK, headers=headers).json()["revision"]["fields"]
    assert test_page_builder.without_generated_ids(fields)["blocks"][0]["blocks"] == [quote("A"), quote("B")]
    localized = deepcopy(fields)
    localized["blocks"][0]["blocks"].reverse()
    saved = change("save", fields=localized, locale="ru")
    token = client.post(WORK + "/" + saved["id"] + "/preview", headers=headers).json()["preview_token"]
    assert client.get(TR + "/ru", params={"draft_token": token}).json()["fields"] == localized
    for action in ("submit", "approve", "publish"):
        change(action)
    assert client.get(TR + "/ru").json()["fields"] == localized
    assert client.get(LIVE).json()["fields"] == fields
    change("undo", revision=saved["id"])
    for action in ("submit", "approve", "publish"):
        change(action)
    assert client.get(LIVE).json()["fields"] == page["fields"]
