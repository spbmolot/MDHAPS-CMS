"""Nested visual blocks use the regular schema and publication pipeline."""

from copy import deepcopy
from typing import Any

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.services.content_types import validate_content_fields, validate_type_definition
from app.services.search_indexer import _nested_text
from app.services.site_audit import Reference, inspect_values
from app.services.themes import block_support, scan_themes
from app.services.translation_state import translation_fields
from tests import test_page_builder
from tests.test_i18n import create_locale

builder = test_page_builder.builder
Block = dict[str, Any]
QUOTE = {"type": "quote", "title": "Editorial team", "text": "Welcome"}
LAYOUT = {
    "tracks": [1, 3, 12, 2],
    "vertical": "center",
    "tablet": {"tracks": [1, 2], "vertical": "end"},
    "mobile": {"tracks": [1], "vertical": "start"},
}


def container(*blocks: Block) -> Block:
    return {"type": "container", "blocks": list(blocks), "_design": deepcopy(LAYOUT)}


def nested_schema(blocks: Block) -> Block:
    variant = next(item for item in blocks["block_types"] if item["name"] == "container")
    return next(f for f in variant["children"] if f["name"] == "blocks")


def schema() -> dict[str, Any]:
    definition: dict[str, Any] = test_page_builder.example("content-types")["page"]
    return definition


@pytest.mark.parametrize(
    "invalid",
    [
        {"tracks": []},
        {"tracks": [1, 1, 1, 1, 1]},
        {"tracks": [0]},
        {"tracks": [13]},
        {"tracks": [False]},
        {"tracks": ["2"]},
        {"tracks": "1fr"},
        {"tracks": [1.5]},
        {"span": 0},
        {"span": 5},
        {"span": True},
        {"vertical": "top"},
    ],
)
def test_invalid_grid_settings_are_rejected_on_nested_blocks(invalid: dict[str, object]) -> None:
    quote = {**QUOTE, "_design": {"tablet": invalid}}
    data = {"blocks": [container(container(quote))]}
    _, errors = validate_content_fields(schema(), data, translation=True)
    path = "blocks.0.blocks.0.blocks.0._design.tablet." + next(iter(invalid))
    assert len(errors) == 1 and errors[0]["field"].startswith(path)


def test_nested_schema_limits_do_not_apply_to_unrelated_types() -> None:
    definition = schema()
    blocks = next(field for field in definition["fields"] if field["name"] == "blocks")
    nested = nested_schema(blocks)
    deepest = nested_schema(nested)
    validate_type_definition("page", definition)
    extra = next(item for item in nested["block_types"] if item["name"] == "container")
    # Keep this test within the generic limit of four composite levels.
    third = deepcopy(extra)
    nested_schema({"block_types": [third]})["block_types"] = [
        item for item in deepest["block_types"] if item["name"] == "quote"
    ]
    deepest["block_types"].append(third)
    with pytest.raises(ValidationError, match="nested page containers"):
        validate_type_definition("page", definition)
    validate_type_definition("custom", definition)
    deepest["block_types"].pop()
    nested["required"] = False
    with pytest.raises(ValidationError, match="required 'blocks'"):
        validate_type_definition("page", definition)
    nested["required"] = True
    nested["block_types"].append(next(b for b in blocks["block_types"] if b["name"] == "hero"))
    with pytest.raises(ValidationError, match="inside a page container"):
        validate_type_definition("page", definition)


def test_nested_release_check_never_trusts_an_older_schema(test_settings: Settings) -> None:
    manifests = scan_themes(test_settings)
    default = block_support("default", manifests["default"])
    studio = block_support("studio", manifests["studio"])
    shared = {"blocks": [container(container(QUOTE))]}
    for theme in [default, studio]:
        theme.check(shared)
        for kind in ("hero", "service_grid", "container"):
            with pytest.raises(HTTPException, match=r"blocks\.0\.blocks\.0\.blocks\.0"):
                theme.check({"blocks": [container(container({"type": kind}))]})
        with pytest.raises(HTTPException, match="non-empty"):
            theme.check({"blocks": [container()]})
    mixed = {"blocks": [container(container({"type": "gallery"}))]}
    default.check(mixed)
    with pytest.raises(HTTPException, match="gallery"):
        studio.check(mixed)


def test_media_links_translation_and_search_include_nested_sections() -> None:
    image = "/uploads/phone.png"
    block = container(
        container(
            {
                **QUOTE,
                "_design": {"span": 4, "vertical": "stretch", "mobile": {"backgroundImage": image}},
            },
            {"type": "text", "body": '<a href="/blog/updates">Updates</a>'},
            {"type": "gallery", "items": [{"image": "/uploads/gallery.webp", "alt": "Museum"}]},
        )
    )
    fields = {"title": "Intro", "blocks": [block]}
    definition = schema()
    saved, errors = validate_content_fields(definition, fields)
    assert not errors and saved == fields
    references, _ = inspect_values(fields, definition["fields"])
    prefix = "blocks[0].blocks[0].blocks"
    assert references == [
        Reference(prefix + "[0]._design.mobile.backgroundImage", image),
        Reference(prefix + "[1].body", "/blog/updates"),
        Reference(prefix + "[2].items[0].image", "/uploads/gallery.webp"),
    ]
    indexed = " ".join(_nested_text(definition["fields"], fields))
    assert "Welcome" in indexed and "Updates" in indexed and "/uploads" not in indexed
    translated = translation_fields(fields)
    assert "_design" not in repr(translated)
    assert translated["blocks"][0]["blocks"][0]["blocks"][0] == QUOTE


def test_reuse_translate_and_publish_nested_blocks(
    builder: tuple[TestClient, dict[str, str], dict[str, Any]],
) -> None:
    client, headers, _ = builder
    create_locale(client, headers)
    url = "/api/content/page/open-studio"
    block = container(container({**QUOTE, "_design": {"span": 2, "mobile": {"span": 1}}}))
    data = {"blocks": [block]}
    section = {"name": "Composite", "block": block}
    assert client.post("/api/sections", headers=headers, json=section).status_code == 201
    assert client.get("/api/sections", headers=headers).json()[0]["block"] == block
    assert client.put(url, headers=headers, json={"fields": data}).is_success
    stored = {"blocks": client.get(url).json()["fields"]["blocks"]}
    assert test_page_builder.without_generated_ids(stored) == data
    translated = {"locale_code": "ru", "status": "published", "fields": data}
    tr = "/api/i18n/content/page/open-studio/translations"
    response = client.post(tr, headers=headers, json=translated)
    assert response.status_code == 201 and response.json()["fields"] == stored
    bad = container(container(container(QUOTE)))
    assert (
        client.post("/api/sections", headers=headers, json={**section, "block": bad}).status_code
        == 422
    )
    assert client.put(url, headers=headers, json={"fields": {"blocks": [bad]}}).status_code == 422
    assert (
        client.put(tr + "/ru", headers=headers, json={"fields": {"blocks": [bad]}}).status_code
        == 422
    )
    assert client.get(url).json()["fields"]["blocks"] == stored["blocks"]
    assert client.get(tr + "/ru").json()["fields"] == stored
