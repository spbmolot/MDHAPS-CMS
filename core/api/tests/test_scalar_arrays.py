"""Homogeneous scalar lists in REST schemas, translations, snapshots and search."""

import pytest
from pydantic import ValidationError

from app.services.content_types import ContentTypeCreate, validate_content_fields
from app.services.search_indexer import build_search_document, build_translation_search_document
from tests.test_composite_fields import field


def array(name, kind, **element):
    return field(name, "array", item={"type": kind, **element}, maxItems=3)


def test_scalar_lists_validate_each_index_with_the_same_rules_as_fields():
    examples = {
        "text": ("abc", 9),
        "textarea": ("text", []),
        "richtext": ("<p>text</p>", {}),
        "number": (0, False),
        "boolean": (False, 1),
        "date": ("2026-04-03", "2026-28-05"),
        "datetime": ("2026-04-03T10:30:00Z", "bad date"),
        "image": ("/uploads/img.png", {"url": "file"}),
        "file": ("/uploads/file.txt", 3),
        "select": ("one", "three"),
        "relation": ("related", ["related"]),
    }
    for kind, (valid, invalid) in examples.items():
        params = {"options": ["one", "two"]} if kind == "select" else {}
        definition = {"fields": [array("values", kind, **params)]}
        values = {"values": [valid, invalid, None]}
        normalized, errors = validate_content_fields(definition, values)
        assert normalized == values
        assert [(e["field"], e["type"]) for e in errors] == [("values.1", kind), ("values.2", kind)]


def test_scalar_items_do_not_relax_recursive_schema_rules():
    for item in [
        {}, {"type": "object", "children": None}, {"type": "array"}, {"type": "blocks"},
        {"type": "text", "children": [field("x", "text")]},
        {"type": "select"}, {"type": "select", "options": ["yes", "yes"]},
        {"type": "boolean", "options": ["yes"]}, {"type": "text", "relation_type": "post"},
    ]:
        with pytest.raises(ValidationError):
            ContentTypeCreate(name="sample", label="Sample", fields=[field("choices", "array", item=item)])
    with pytest.raises(ValidationError, match="invalid default"):
        ContentTypeCreate(name="sample", label="Sample", fields=[
            {**array("scores", "number"), "default": [3, "bad"]},
        ])


def test_scalar_arrays_round_trip_and_replace_translations_atomically(api):
    client, admin = api
    fields = [
        {**array("topics", "text", children=None), "required": True},
        array("links", "relation", relation_type="post"),
        field("details", "object", children=[
            array("modes", "select", options=["public", "private"]),
            array("lines", "richtext"),
        ]),
    ]
    schema = {"name": "manual", "label": "Manual", "fields": fields}
    response = client.post("/api/content-types", headers=admin, json=schema)
    assert response.status_code == 201, response.text
    exported = client.get("/api/content-types/export", headers=admin).json()["manual"]
    assert exported["fields"][1]["item"]["relation_type"] == "post"
    imported = client.post("/api/content-types/import", headers=admin, json={"manual": exported})
    assert imported.json()["unchanged"] == 1
    original = {
        "topics": ["summer", "fruit"],
        "links": ["orchard-reference"],
        "details": {"modes": ["private"], "lines": ["<p>Apple</p>", "<p>Tree</p>"]},
    }
    url = "/api/content/manual"
    response = client.post(url, headers=admin, json={"slug": "plants", "fields": original})
    assert response.status_code == 201, response.text
    created = response.json()
    url += "/plants"
    for value, path in [
        ({"topics": ["ok", " "]}, "topics.1"),
        ({"topics": []}, "topics"),
        ({"topics": ["a", "b", "c", "d"]}, "topics"),
        ({"details": {"modes": ["wrong"]}}, "details.modes.0"),
    ]:
        response = client.put(url, headers=admin, json={"fields": value})
        assert response.status_code == 422
        assert response.json()["detail"][0]["field"] == path
    assert client.get(url, headers=admin).json()["version"] == 1
    assert client.put(url, headers=admin, json={"fields": {"topics": ["new"]}}).status_code == 200
    restored = client.post(f"{url}/versions/1/restore", headers=admin)
    assert restored.status_code == 200 and restored.json()["new_version"] == 3
    assert client.get(url, headers=admin).json()["fields"] == original
    assert client.post("/api/i18n/locales", headers=admin, json={
        "code": "ru", "name": "Russian", "native_name": "Русский",
    }).status_code == 201
    translation_url = "/api/i18n/content/manual/plants/translations"
    rejected = client.post(translation_url, headers=admin, json={
        "locale_code": "ru", "fields": {"topics": ["Лето", 4]},
    })
    assert rejected.status_code == 422 and rejected.json()["detail"][0]["field"] == "topics.1"
    translated = {"topics": ["Лето"]}
    response = client.post(translation_url, headers=admin, json={"locale_code": "ru", "fields": translated})
    assert response.status_code == 201 and response.json()["fields"] == translated
    assert build_search_document(created, definitions=fields)["body"] == "summer fruit Apple Tree"
    assert build_translation_search_document(created, translated, fields)["body"] == "Лето Apple Tree"
