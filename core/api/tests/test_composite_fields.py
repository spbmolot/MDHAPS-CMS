"""Recursive schemas, validation and atomic replacement of composite content."""

from copy import deepcopy

import pytest
from pydantic import ValidationError

from app.services.content_types import ContentTypeCreate, validate_content_fields
from tests.test_page_builder import without_generated_ids


def field(name, kind, **kwargs):
    return {"name": name, "label": name.title(), "type": kind, **kwargs}


TITLE = field("title", "text", required=True)
CARDS = field(
    "cards", "array", required=True, maxItems=2,
    item={"children": [
        TITLE,
        field("style", "select", options=["dark", "light"], default="light"),
        field("price", "number"),
        field("hidden", "boolean"),
    ]},
)
HERO = {"name": "hero", "label": "Hero", "children": [TITLE]}
GRID = {"name": "grid", "label": "Grid", "children": [CARDS]}
BLOCKS = field("blocks", "blocks", required=True, block_types=[HERO, GRID], max_items=3)
LAYOUT = {
    "name": "landing", "label": "Landing",
    "fields": [
        TITLE, BLOCKS,
        field("link", "object", children=[TITLE, field("href", "text")]),
    ],
}


def layout_fields():
    return {
        "title": "Landing",
        "blocks": [
            {"type": "hero", "title": "Welcome", "analytics": {"key": 1}},
            {"type": "grid", "cards": [
                {"title": "First", "price": 0, "hidden": False, "extra": "custom"},
                {"title": "Second", "price": None, "style": "dark"},
            ]},
        ],
        "link": {"title": "Read more", "custom": True},
    }


@pytest.mark.parametrize(
    "invalid",
    [
        field("obj", "object"),
        field("obj", "object", children=[]),
        field("obj", "object", children=[TITLE, TITLE]),
        field("obj", "object", children=[field("x.y", "text")]),
        field("obj", "object", children=[TITLE], default={}),
        field("arr", "array", item={"type": "text", "children": [TITLE]}),
        field("arr", "array", item={"children": [field("choice", "select")]}),
        field("arr", "array", children=[TITLE]),
        field("list", "blocks", block_types=[]),
        field("list", "blocks", block_types=[HERO, HERO]),
        field("list", "blocks", block_types=[{**HERO, "children": [field("type", "text")]}]),
        field("list", "blocks", block_types=[HERO], maxItems=0),
        field("list", "blocks", block_types=[HERO], maxItems=True),
        field("scalar", "text", maxItems=3),
        field("scalar", "text", children=[TITLE]),
    ],
)
def test_invalid_recursive_schema(invalid):
    with pytest.raises(ValidationError):
        ContentTypeCreate.model_validate({**LAYOUT, "fields": [invalid]})


def test_depth_counts_composites_not_scalars_or_item_wrappers():
    four_levels = field("section", "object", children=[field("inner", "object", children=[BLOCKS])])
    ContentTypeCreate.model_validate({**LAYOUT, "fields": [four_levels]})
    too_deep = field("outer", "object", children=[four_levels])
    with pytest.raises(ValidationError, match="4 composite levels"):
        ContentTypeCreate.model_validate({**LAYOUT, "fields": [too_deep]})


def test_recursive_fields_report_each_bad_path_without_mutating_input():
    values = {
        "title": "Title",
        "blocks": [
            {"type": "hero", "title": " "},
            {"type": "grid", "cards": [{"price": True, "hidden": 1}, "not an object"]},
            {"type": ["invalid"]},
        ],
        "link": {},
    }
    original = deepcopy(values)
    _, errors = validate_content_fields(LAYOUT, values)
    assert values == original
    assert {error["field"] for error in errors} == {
        "blocks.0.title", "blocks.1.cards.0.title", "blocks.1.cards.0.price",
        "blocks.1.cards.0.hidden", "blocks.1.cards.1", "blocks.2.type", "link.title",
    }


def test_layout_import_round_trip_defaults_partial_update_and_atomic_error(api):
    client, admin = api
    created = client.post("/api/content-types", headers=admin, json=LAYOUT)
    assert created.status_code == 201, created.text
    blocks = created.json()["fields"][1]
    assert blocks["maxItems"] == 3
    cards = blocks["block_types"][1]["children"][0]
    assert cards["maxItems"] == 2 and cards["item"]["type"] == "object"
    exported = client.get("/api/content-types/export", headers=admin).json()["landing"]
    imported = client.post("/api/content-types/import", headers=admin, json={"landing": exported})
    assert imported.json()["unchanged"] == 1

    values = layout_fields()
    created = client.post(
        "/api/content/landing", headers=admin, json={"slug": "test", "fields": values}
    )
    assert created.status_code == 201, created.text
    first, second = values["blocks"][1]["cards"]
    first["style"] = "light"
    del second["price"]
    assert without_generated_ids(created.json()["fields"]) == values
    values = created.json()["fields"]

    url = "/api/content/landing/test"
    for patch, path in (
        ({"blocks": {}}, "blocks"),
        ({"blocks": []}, "blocks"),
        ({"blocks": [None]}, "blocks.0"),
        ({"blocks": [{}]}, "blocks.0.type"),
        ({"blocks": [{"type": "unknown"}]}, "blocks.0.type"),
        ({"blocks": [values["blocks"][0]] * 4}, "blocks"),
        ({"blocks": [{"type": "grid", "cards": []}]}, "blocks.0.cards"),
        ({"blocks": [{"type": "grid", "cards": [first] * 3}]}, "blocks.0.cards"),
        ({"blocks": [{"type": "grid", "cards": [first, {**second, "style": "bad"}]}]},
         "blocks.0.cards.1.style"),
        ({"link": []}, "link"),
    ):
        invalid = client.put(
            url, headers=admin, json={"fields": {**patch, "title": "Must not persist"}}
        )
        assert invalid.status_code == 422, invalid.text
        assert invalid.json()["detail"][0]["field"] == path
    stored = client.get(url, headers=admin).json()
    assert stored["version"] == 1 and stored["fields"] == values
    saved = client.put(
        url, headers=admin, json={"fields": {"link": None, "blocks": values["blocks"][::-1]}}
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["fields"] == {"title": "Landing", "blocks": values["blocks"][::-1]}


def test_translation_accepts_partial_fields_but_checks_the_whole_supplied_block(api):
    client, admin = api
    assert client.post("/api/content-types", headers=admin, json=LAYOUT).status_code == 201
    assert client.post(
        "/api/content/landing", headers=admin, json={"slug": "test", "fields": layout_fields()}
    ).status_code == 201
    assert client.post(
        "/api/i18n/locales", headers=admin,
        json={"code": "ru", "name": "Russian", "native_name": "Русский"},
    ).status_code == 201
    url = "/api/i18n/content/landing/test/translations"
    invalid = client.post(url, headers=admin, json={
        "locale_code": "ru", "fields": {"blocks": [{"type": "hero"}]},
    })
    assert invalid.status_code == 422 and invalid.json()["detail"][0]["field"] == "blocks.0.title"
    valid = client.post(url, headers=admin, json={
        "locale_code": "ru",
        "fields": {"blocks": [{"type": "grid", "cards": [{"title": "Карточка"}]}]},
    })
    assert valid.status_code == 201, valid.text
    assert without_generated_ids(valid.json()["fields"]) == {
        "blocks": [{"type": "grid", "cards": [{"title": "Карточка", "style": "light"}]}]
    }
    failed = client.put(url + "/ru", headers=admin, json={"fields": {"link": {"href": "/ru"}}})
    assert failed.status_code == 422 and failed.json()["detail"][0]["field"] == "link.title"
    assert client.get(url + "/ru", headers=admin).json()["fields"] == valid.json()["fields"]
    fallback = client.put(url + "/ru", headers=admin, json={"fields": {"blocks": [], "link": {}}})
    assert fallback.status_code == 200
