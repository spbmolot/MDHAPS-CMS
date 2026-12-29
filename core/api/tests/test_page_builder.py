"""An importable page template exercised through the same endpoints as the editor."""

import asyncio
import json
import re
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

from app.services import search_indexer

EXAMPLES = Path(__file__).resolve().parents[3] / "examples" / "page-builder"


def example(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((EXAMPLES / f"{name}.json").read_text(encoding="utf-8"))
    return data


def without_generated_ids(fields: dict[str, Any]) -> dict[str, Any]:
    """Assert unique IDs, then compare every pre-existing key with the input fixture."""
    result = deepcopy(fields)
    seen = set()

    def visit(row: dict[str, Any]) -> None:
        for block in row.get("blocks", []):
            token = block.pop("_block_id")
            assert re.fullmatch("[a-f0-9]{32}", token) and token not in seen
            seen.add(token)
            visit(block)

    visit(result)
    return result


@pytest.fixture
def builder(api):
    client, headers = api
    response = client.post("/api/content-types/import", headers=headers, json=example("content-types"))
    assert response.status_code == 200, response.text
    page = example("page")
    page["status"] = "published"
    created = client.post("/api/content/page", headers=headers, json=page)
    assert created.status_code == 201, created.text
    assert without_generated_ids(created.json()["fields"]) == page["fields"]
    page["fields"] = created.json()["fields"]
    return client, headers, page


def test_snapshot_reorder_restore_and_schema_change(builder):
    client, headers, page = builder
    url = "/api/content/page/open-studio"
    blocks = page["fields"]["blocks"]
    updated = client.put(url, headers=headers, json={
        "expected_version": 1, "fields": {"blocks": list(reversed(blocks))}
    })
    assert updated.status_code == 200, updated.text
    restored = client.post(f"{url}/versions/1/restore?expected_version=2", headers=headers)
    assert restored.status_code == 200, restored.text
    assert client.get(url).json()["fields"] == page["fields"]
    assert client.get(f"{url}/versions/2", headers=headers).json()["fields"]["blocks"] == blocks[::-1]

    fields = example("content-types")["page"]["fields"]
    fields[-1]["block_types"].pop()
    # An active CTA must be migrated before removing its block type. Earlier
    # snapshots stay readable but are checked against the new schema on restore.
    blocked = client.put("/api/content-types/page", json={"fields": fields}, headers=headers)
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["changes"][0]["examples"][0]["field"].endswith(".type")
    assert client.put(url, headers=headers, json={"fields": {"blocks": blocks[:-1]}}).is_success
    assert client.put("/api/content-types/page", json={"fields": fields}, headers=headers).is_success
    rejected = client.post(f"{url}/versions/2/restore?expected_version=4", headers=headers)
    assert rejected.status_code == 422
    assert rejected.json()["detail"][0]["field"].startswith("blocks.0")
    current = client.get(url).json()
    assert current["version"] == 4
    assert current["fields"] == {**page["fields"], "blocks": blocks[:-1]}


def test_compare_nested_paths_without_changing_legacy_response(builder):
    client, headers, page = builder
    url = "/api/content/page/open-studio"
    blocks = page["fields"]["blocks"]
    original = blocks[1]["items"][0]["title"]
    blocks[1]["items"][0]["title"] = "New equipment"
    removed = blocks.pop()
    assert client.put(url, headers=headers, json={"fields": {"blocks": blocks}}).is_success
    result = client.get(url + "/versions/compare?version_a=1&version_b=2", headers=headers).json()
    assert result["changes"]["fields"]["blocks"]["new"] == blocks
    assert result["differences"] == [
        {"kind": "replace", "path": ["fields", "blocks", 1, "items", 0, "title"],
         "old": original, "new": "New equipment"},
        {"kind": "remove", "path": ["fields", "blocks", 3], "old": removed},
    ]
    inverse = client.get(url + "/versions/compare?version_a=2&version_b=1", headers=headers).json()
    assert inverse["differences"][1] == {"kind": "add", "path": ["fields", "blocks", 3], "new": removed}


def test_typed_json_and_translation_replacement(builder):
    client, headers, page = builder
    fields = example("content-types")["page"]["fields"]
    fields += [
        {"name": "box", "type": "object", "label": "Box", "children": [fields[0]]},
        {"name": "rows", "type": "array", "label": "Rows", "item": {"children": [fields[0]]}},
    ]
    assert client.put("/api/content-types/page", headers=headers, json={"fields": fields}).is_success
    original = {"box": {"title": "A", "extra": "B"}, "rows": [{"title": "row"}]}
    assert client.put("/api/content/page/open-studio", headers=headers, json={"fields": original}).is_success
    assert client.post("/api/i18n/locales", headers=headers, json={
        "code": "ru", "name": "Russian", "native_name": "Русский"
    }).is_success
    translated = {"box": {"title": "Вместе"}, "blocks": [{"type": "text", "body": "<p>Набор</p>"}]}
    response = client.post("/api/i18n/content/page/open-studio/translations", headers=headers, json={
        "locale_code": "ru", "status": "published", "fields": {**translated, "rows": []}
    })
    assert response.status_code == 201, response.text
    assert without_generated_ids(response.json()["fields"]) == {**translated, "rows": []}
    translated["blocks"] = response.json()["fields"]["blocks"]
    query = """{
        page(slug: "open-studio") { blocks box rows }
        ru: page(slug: "open-studio", locale: "ru") { blocks box rows fieldsJson }
    }"""
    result = client.post("/api/graphql", json={"query": query}).json()
    assert "errors" not in result, result
    assert result["data"]["page"] == {**original, "blocks": page["fields"]["blocks"]}
    ru = result["data"]["ru"]
    assert ru["box"] == translated["box"]  # No implicit nested merge
    assert ru["blocks"] == translated["blocks"]
    assert ru["rows"] == original["rows"]
    assert ru["fieldsJson"] == {**page["fields"], **original, **translated}


def test_nested_text_in_live_and_rebuilt_search_documents(api, monkeypatch):
    client, headers = api
    writes = {}

    async def collect(batch, index_name, strict=False):
        writes[index_name] = batch[0]["body"]

    async def noop(*args, **kwargs):
        pass

    monkeypatch.setattr(search_indexer, "index_content_batch", collect)
    monkeypatch.setattr(search_indexer, "staged_indexes", lambda names, **kw: nullcontext({n: n for n in names}))
    for fn in ("setup_content_indexes", "delete_content_from_index"):
        monkeypatch.setattr(search_indexer, fn, noop)
    for code in ("en", "ru"):
        response = client.post("/api/i18n/locales", headers=headers, json={
            "code": code, "name": code, "native_name": code, "is_default": code == "en"
        })
        assert response.status_code == 201, response.text
    assert client.post("/api/content-types/import", headers=headers, json=example("content-types")).is_success
    page = example("page")
    page["fields"]["blocks"][0].update(image="/uploads/xyz.png", unknown="privatekey")
    created = client.post("/api/content/page", headers=headers, json={**page, "status": "published"})
    assert created.status_code == 201, created.text
    original = writes["page_en"]
    assert "Mix the ink" in original and "Explore the journal" in original
    assert "Doors open at 10 am" in original and "<strong>" not in original
    assert "xyz.png" not in original and "privatekey" not in original
    response = client.post("/api/i18n/content/page/open-studio/translations", headers=headers, json={
        "locale_code": "ru", "status": "published",
        "fields": {"blocks": [{"type": "text", "body": "<b>Литография</b>"}]}
    })
    assert response.status_code == 201, response.text
    assert writes == {"page_en": original, "page_ru": "Литография"}
    writes.clear()
    assert asyncio.run(search_indexer.reindex()) == 1
    assert writes == {"page_en": original, "page_ru": "Литография"}
