"""Block design is part of the page revision, not a stylesheet supplied by its author."""

import json
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import get_settings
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
RESPONSIVE = {
    **DESIGN,
    "columns": 4,
    "artwork": "pottery",
    "gap": 96,
    "radius": 80,
    "tablet": {"columns": 2, "gap": 0, "hidden": True, "backgroundImage": "/uploads/tablet.webp"},
    "mobile": {
        "columns": 1,
        "radius": 0,
        "hidden": False,
        "padX": 12,
        "headingSize": 32,
        "backgroundImage": "/uploads/mobile.avif",
    },
}


@pytest.mark.parametrize(
    "design",
    [
        "color: red",
        [],
        None,
        {"css": "display:none"},
        {"font": "monospace"},
        {"artwork": "unlisted"},
        {"weight": 401},
        {"align": "left"},
        {"size": True},
        {"size": 37},
        {"headingSize": 17},
        {"headingSize": 97},
        {"padX": 121},
        {"padY": -1},
        {"padY": 1.5},
        {"gap": -1},
        {"gap": 97},
        {"radius": -1},
        {"radius": 81},
        {"columns": 0},
        {"columns": 5},
        {"columns": True},
        {"hidden": 0},
        {"hidden": "false"},
        {"tablet": []},
        {"mobile": None},
        {"desktop": {}},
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


@pytest.mark.parametrize("device", ["tablet", "mobile"])
@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("artwork", "url(x)"),
        ("columns", "2"),
        ("gap", 96.1),
        ("radius", False),
        ("hidden", 1),
        ("size", 11),
        ("color", "#fff;display:none"),
        ("backgroundImage", "https://example.org/x.jpg"),
        ("backgroundImage", "/uploads/../x.png"),
        ("css", "display:none"),
        ("tablet", {}),
        ("mobile", {}),
    ],
)
def test_viewport_uses_same_limits_and_rejects_recursion(
    device: str, key: str, value: object
) -> None:
    design = {**DESIGN, device: {key: value}}
    block = {"type": "hero", "title": "Title", "_design": design}
    _, errors = validate_content_fields(LAYOUT, {"blocks": [block]}, translation=True)
    assert [err["field"] for err in errors] == [f"blocks.0._design.{device}.{key}"]


@pytest.mark.parametrize(
    "design",
    [
        DESIGN,
        RESPONSIVE,
        {"mobile": {"hidden": True}},
        {"backgroundImage": None},
        {**DESIGN, "mobile": {"backgroundImage": None}},
    ],
)
def test_translation_keeps_sparse_overrides_without_inserting_defaults(
    design: dict[str, Any],
) -> None:
    fields = {"blocks": [{"type": "hero", "title": "Title", "_design": design}]}
    saved, errors = validate_content_fields(LAYOUT, fields, translation=True)
    assert not errors and saved == fields


def test_design_is_reserved_only_for_block_instances():
    schema = deepcopy(LAYOUT)
    schema["fields"].append(field("_design", "text"))
    ContentTypeCreate.model_validate(schema)
    schema["fields"][1]["block_types"][0]["children"].append(field("_design", "text"))
    with pytest.raises(ValidationError, match="_design"):
        ContentTypeCreate.model_validate(schema)


@pytest.mark.parametrize("theme", ["default", "studio"])
def test_shared_sections_publish_with_the_installed_theme_schema(
    api: tuple[TestClient, dict[str, str]],
    theme: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    client, headers = api
    monkeypatch.setattr(get_settings(), "config_dir", tmp_path)
    if theme == "studio":
        profile = test_page_builder.EXAMPLES.parent / "studio" / "site.json"
        types = json.loads(profile.read_text("utf-8"))["types"]
        assert client.put("/api/themes/active", headers=headers, json={"name": theme}).is_success
    else:
        types = test_page_builder.example("content-types")
    assert client.post("/api/content-types/import", headers=headers, json=types).is_success
    blocks: list[dict[str, Any]] = [
        {"type": kind, "title": kind, "items": [{"title": "First", "text": "Details"}]}
        for kind in ("stats", "steps", "faq", "pricing")
    ]
    blocks[-1]["items"][0]["price"] = "€25"
    blocks.append({"type": "quote", "title": "Author", "text": "Review"})
    for block in blocks:
        block["_design"] = RESPONSIVE
    blocks[-1]["_design"] = {**DESIGN, "mobile": {"backgroundImage": None}}
    fields = {"title": "Services", "blocks": blocks}
    response = client.post(
        "/api/content/page",
        headers=headers,
        json={"slug": "overview", "fields": fields, "status": "published"},
    )
    assert response.status_code == 201, response.text
    stored = client.get("/api/content/page/overview").json()["fields"]
    assert stored == response.json()["fields"]
    assert test_page_builder.without_generated_ids(stored) == fields


@pytest.mark.parametrize(
    ("design", "invalid", "path"),
    [(DESIGN, {"padY": -10}, "padY"), (RESPONSIVE, {"mobile": {"columns": 0}}, "mobile.columns")],
)
def test_design_survives_library_preview_release_and_undo(
    builder: tuple[TestClient, dict[str, str], dict[str, Any]],
    design: dict[str, Any],
    invalid: dict[str, Any],
    path: str,
) -> None:
    client, headers, page = builder
    url = "/api/content/page/open-studio"
    work = "/api/editorial/page/open-studio"
    original = page["fields"]
    updated = deepcopy(original)
    hero = updated["blocks"][0]

    def change(action: str, expected: int = 200, **kwargs: object) -> dict[str, Any]:
        view = client.get(work, headers=headers).json()
        response = client.post(work, headers=headers, json=body(view, action, **kwargs))
        assert response.status_code == expected, response.text
        result: dict[str, Any] = response.json()
        return result

    hero["_design"] = invalid
    section = {"name": "Feature", "block": hero}
    assert client.post("/api/sections", json=section, headers=headers).status_code == 422
    assert client.put(url, json={"fields": updated}, headers=headers).status_code == 422
    change("save", fields=updated)  # Autosave permits incomplete fields until submission.
    assert change("submit", 422)["detail"][0]["field"] == f"blocks.0._design.{path}"

    hero["_design"] = design
    saved = client.post("/api/sections", json=section, headers=headers)
    assert saved.status_code == 201 and saved.json()["block"] == hero
    assert client.get("/api/sections", headers=headers).json() == [saved.json()]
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
