"""Block design is part of the page revision, not a stylesheet supplied by its author."""

from copy import deepcopy

import pytest
from pydantic import ValidationError

from app.services.content_types import ContentTypeCreate, validate_content_fields
from tests import test_page_builder
from tests.test_composite_fields import LAYOUT, field
from tests.test_editorial import body

builder = test_page_builder.builder
DESIGN = {
    "padX": 0,
    "padY": 160,
    "color": "#ffffff",
    "background": "#00CCAA",
    "backgroundImage": "/uploads/Мои фото/20270101_123.webp",
    "align": "end",
    "weight": 600,
    "font": "serif",
    "size": 12,
    "headingSize": 96,
}


@pytest.mark.parametrize(
    "design",
    [
        "color: red",
        [],
        None,
        {"css": "display:none"},
        {"font": "monospace"},
        {"weight": 401},
        {"align": "left"},
        {"size": True},
        {"size": 37},
        {"headingSize": 17},
        {"headingSize": 97},
        {"padX": 121},
        {"padY": -1},
        {"padY": 1.5},
        {"color": "#abc"},
        {"background": "#ff00ff;position:fixed"},
        {"backgroundImage": "https://example.org/x.jpg"},
        {"backgroundImage": "//example.org/uploads/photo.jpg"},
        {"backgroundImage": "/uploads/../photo.jpg"},
        {"backgroundImage": "/uploads/%2e%2e/photo.jpg"},
        {"backgroundImage": '/uploads/file");color:red;url("x.jpg'},
        {"backgroundImage": "/uploads/readme.txt"},
    ],
)
def test_invalid_design_reports_block_path(design):
    block = {"type": "hero", "title": "Title", "_design": design}
    _, errors = validate_content_fields(LAYOUT, {"blocks": [block]}, translation=True)
    suffix = "." + next(iter(design)) if isinstance(design, dict) else ""
    assert [err["field"] for err in errors] == ["blocks.0._design" + suffix]


def test_design_is_reserved_only_for_block_instances():
    schema = deepcopy(LAYOUT)
    schema["fields"].append(field("_design", "text"))
    ContentTypeCreate.model_validate(schema)
    schema["fields"][1]["block_types"][0]["children"].append(field("_design", "text"))
    with pytest.raises(ValidationError, match="_design"):
        ContentTypeCreate.model_validate(schema)


def test_design_survives_library_preview_release_and_undo(builder):
    client, headers, page = builder
    url = "/api/content/page/open-studio"
    work = "/api/editorial/page/open-studio"
    original = page["fields"]
    updated = deepcopy(original)
    hero = updated["blocks"][0]

    def change(action, expected=200, **kwargs):
        view = client.get(work, headers=headers).json()
        response = client.post(work, headers=headers, json=body(view, action, **kwargs))
        assert response.status_code == expected, response.text
        return response.json()

    hero["_design"] = {"padY": -10}
    section = {"name": "Feature", "block": hero}
    assert client.post("/api/sections", json=section, headers=headers).status_code == 422
    assert client.put(url, json={"fields": updated}, headers=headers).status_code == 422
    change("save", fields=updated)  # Autosave permits incomplete fields until submission.
    assert change("submit", 422)["detail"][0]["field"] == "blocks.0._design.padY"

    hero["_design"] = DESIGN
    saved = client.post("/api/sections", json=section, headers=headers)
    assert saved.status_code == 201 and saved.json()["block"] == hero
    revision = change("save", fields=updated)
    token = client.post(f"{work}/{revision['id']}/preview", headers=headers).json()["preview_token"]
    assert client.get(url, params={"draft_token": token}).json()["fields"] == updated
    assert client.get(url).json()["fields"] == original
    for action in ("submit", "approve", "publish"):
        change(action)
    assert client.get(url).json()["fields"] == updated
    change("undo", revision=revision["id"])
    for action in ("submit", "approve", "publish"):
        change(action)
    assert client.get(url).json()["fields"] == original
