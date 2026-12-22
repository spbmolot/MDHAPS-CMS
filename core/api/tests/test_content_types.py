"""Database-backed content types and content field validation."""

import asyncio
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from uuid import uuid4

import app.api.content as content_api
import app.api.content_types as schema_api
from app.config import get_settings
from app.db.models.plugin import Plugin
from app.services.content_types import clear_content_type_caches
from tests.test_permissions import as_user, create_role


def valid_post_fields(**overrides):
    return {"title": "Title", "body": "Body", **overrides}


def create_content(client, headers, type_name, slug, fields):
    return client.post(
        f"/api/content/{type_name}",
        headers=headers,
        json={"content_type_id": type_name, "slug": slug, "fields": fields},
    )


def product_type(name="product"):
    return {
        "name": name,
        "label": "Product",
        "description": "Products",
        "fields": [
            {"name": "title", "type": "text", "label": "Title", "required": True},
            {"name": "price", "type": "number", "label": "Price", "required": True},
            {"name": "in_stock", "type": "boolean", "label": "In stock", "required": True},
            {"name": "mode", "type": "select", "label": "Mode", "options": ["draft", "live"], "default": "draft"},
            {"name": "release_date", "type": "date", "label": "Release date"},
            {"name": "release_at", "type": "datetime", "label": "Release time"},
            {"name": "image", "type": "image", "label": "Image"},
        ],
    }


def valid_product_fields(**overrides):
    return {
        "title": "Chair",
        "price": 0,
        "in_stock": False,
        "release_date": "2026-12-03",
        "release_at": "2026-12-03T10:30:00Z",
        "image": "/uploads/chair.png",
        **overrides,
    }


def create_type(client, headers, payload):
    response = client.post("/api/content-types", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_post_and_page_are_seeded_on_fresh_database(api):
    client, root = api

    types = {item["name"]: item for item in client.get("/api/content-types", headers=root).json()}

    assert {"post", "page"} <= set(types)
    post_fields = {field["name"]: field for field in types["post"]["fields"]}
    assert post_fields["title"]["required"] is True
    assert post_fields["body"]["required"] is True
    assert types["post"]["id"] != types["page"]["id"]


def test_type_crud_changes_validation_without_restart_and_invalidates_cache(api):
    client, root = api
    payload = {
        "name": "article",
        "label": "Article",
        "fields": [
            {"name": "title", "type": "text", "label": "Title", "required": True},
            {"name": "note", "type": "text", "label": "Note"},
        ],
    }
    created = create_type(client, root, payload)
    assert created["name"] == "article"

    missing = create_content(client, root, "article", "missing-note", {"title": "T"})
    assert missing.status_code == 201, missing.text

    # Tightening a requirement is allowed only after the live data is ready.
    payload["fields"][1]["required"] = True
    blocked = client.put("/api/content-types/article", headers=root, json={"fields": payload["fields"]})
    assert blocked.status_code == 409, blocked.text
    issue = blocked.json()["detail"]["changes"][0]
    assert issue["blocked_records"] == 1
    assert issue["examples"][0]["field"] == "note"
    assert issue["examples"][0]["slug"] == "missing-note"
    assert client.put(
        "/api/content/article/missing-note", headers=root, json={"fields": {"note": "ready"}}
    ).is_success

    # Updating the type is visible immediately even though types are cached.
    updated = client.put("/api/content-types/article", headers=root, json={"fields": payload["fields"]})
    assert updated.status_code == 200, updated.text

    rejected = client.put(
        "/api/content/article/missing-note",
        headers=root,
        json={"fields": {"title": "Changed", "note": ""}},
    )
    assert rejected.status_code == 422
    assert "note" in str(rejected.json()["detail"])

    accepted = client.put(
        "/api/content/article/missing-note",
        headers=root,
        json={"fields": {"note": "now present"}},
    )
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["fields"]["note"] == "now present"

    restore = client.post("/api/content/article/missing-note/versions/1/restore", headers=root)
    assert restore.status_code == 422 and restore.json()["detail"][0]["field"] == "note"
    current = client.get("/api/content/article/missing-note", headers=root).json()
    assert current["fields"]["note"] == "now present"
    assert current["version"] == accepted.json()["version"]

    assert client.delete("/api/content-types/article", headers=root).status_code == 409
    assert client.delete("/api/content/article/missing-note", headers=root).status_code == 204
    assert client.delete("/api/content-types/article", headers=root).status_code == 204
    assert client.get("/api/content-types/article", headers=root).status_code == 404


def test_legacy_json_import_is_idempotent_and_does_not_overwrite_database(api, tmp_path, monkeypatch):
    client, root = api
    legacy_id = str(uuid4())
    legacy = {
        "recipe": {
            "id": legacy_id,
            "name": "recipe",
            "label": "Recipe",
            "description": "Recipes",
            "fields": [{"name": "title", "type": "text", "label": "Title", "required": True}],
        }
    }
    (tmp_path / "content-types.json").write_text(json.dumps(legacy), encoding="utf-8")
    monkeypatch.setattr(get_settings(), "config_dir", tmp_path)

    first = {item["name"]: item for item in client.get("/api/content-types", headers=root).json()}
    assert first["recipe"]["id"] == legacy_id

    changed = client.put("/api/content-types/recipe", headers=root, json={"label": "Changed in DB"})
    assert changed.status_code == 200, changed.text

    # Even if the one-shot initialization is repeated, rows already in the DB win.
    clear_content_type_caches()
    second = {item["name"]: item for item in client.get("/api/content-types", headers=root).json()}
    assert second["recipe"]["id"] == legacy_id
    assert second["recipe"]["label"] == "Changed in DB"
    assert list(json.loads((tmp_path / "content-types.json").read_text(encoding="utf-8"))) == ["recipe"]


def test_export_and_import_roundtrip_is_idempotent(api):
    client, root = api
    imported_id = str(uuid4())
    payload = {
        "imported": {
            "id": imported_id,
            "name": "imported",
            "label": "Imported",
            "fields": [{"name": "title", "type": "text", "label": "Title", "required": True}],
        }
    }

    first = client.post("/api/content-types/import", headers=root, json=payload)
    assert first.status_code == 200, first.text
    assert first.json()["created"] == 1

    second = client.post("/api/content-types/import", headers=root, json=payload)
    assert second.status_code == 200, second.text
    assert second.json()["unchanged"] == 1

    exported = client.get("/api/content-types/export", headers=root)
    assert exported.status_code == 200, exported.text
    assert exported.json()["imported"]["id"] == imported_id
    assert {"post", "page", "imported"} <= set(exported.json())

    mismatch = client.post(
        "/api/content-types/import",
        headers=root,
        json={"other": {"name": "different", "label": "Bad"}},
    )
    assert mismatch.status_code == 422


def test_unknown_type_and_path_body_mismatch_are_rejected(api):
    client, root = api

    unknown = create_content(client, root, "missing", "x", {"title": "T"})
    assert unknown.status_code == 404

    mismatch = client.post(
        "/api/content/post",
        headers=root,
        json={"content_type_id": "page", "slug": "mismatch", "fields": valid_post_fields()},
    )
    assert mismatch.status_code == 422

    omitted = client.post(
        "/api/content/post",
        headers=root,
        json={"slug": "omitted-type", "fields": valid_post_fields()},
    )
    assert omitted.status_code == 201, omitted.text
    assert omitted.json()["content_type_id"] == "post"


def test_required_post_title_and_body_are_enforced(api):
    client, root = api

    for fields in ({"title": "T"}, {"body": "B"}, {"title": "   ", "body": "B"}, {"title": "T", "body": ""}):
        response = create_content(client, root, "post", f"bad-{len(str(fields))}", fields)
        assert response.status_code == 422
        assert "field" in str(response.json()["detail"]) and "type" in str(response.json()["detail"])


def test_primitive_validation_and_defaults_and_unknown_extra_fields(api):
    client, root = api
    create_type(client, root, product_type())

    valid = create_content(client, root, "product", "valid", valid_product_fields(extra="kept"))
    assert valid.status_code == 201, valid.text
    assert valid.json()["fields"]["mode"] == "draft"
    assert valid.json()["fields"]["extra"] == "kept"
    assert valid.json()["fields"]["price"] == 0
    assert valid.json()["fields"]["in_stock"] is False

    bad_payloads = [
        valid_product_fields(price=True),
        valid_product_fields(price="10"),
        valid_product_fields(in_stock=0),
        valid_product_fields(mode="bad"),
        valid_product_fields(release_date="not-a-date"),
        valid_product_fields(release_at="not-a-datetime"),
        valid_product_fields(image=12),
    ]
    for index, fields in enumerate(bad_payloads):
        response = create_content(client, root, "product", f"bad-{index}", fields)
        assert response.status_code == 422, (index, response.text)
        assert "field" in str(response.json()["detail"])


def test_builtin_types_cannot_be_deleted(api):
    client, root = api

    for name in ("post", "page"):
        response = client.delete(f"/api/content-types/{name}", headers=root)
        assert response.status_code == 400
        assert client.get(f"/api/content-types/{name}", headers=root).status_code == 200


def create_machine_key(client, headers, scopes):
    response = client.post("/api/api-keys", headers=headers, json={"name": "machine", "scopes": scopes})
    assert response.status_code == 201, response.text
    key = response.json()["key"]
    return {"Authorization": f"Bearer {key}"}


def test_content_type_reads_require_read_content_scope_for_machine_keys(api):
    client, root = api
    media_key = create_machine_key(client, root, ["read:media"])
    read_key = create_machine_key(client, root, ["read:content"])

    for url in ("/api/content-types", "/api/content-types/post"):
        assert client.get(url, headers=media_key).status_code == 403
        assert client.get(url, headers=read_key).status_code == 200


def test_machine_keys_cannot_manage_content_type_schema_even_with_wildcard(api):
    client, root = api
    wildcard_key = create_machine_key(client, root, ["*"])
    payload = {"name": "machine_type", "label": "Machine", "fields": []}

    assert client.post("/api/content-types", headers=wildcard_key, json=payload).status_code == 403
    assert client.put("/api/content-types/post", headers=wildcard_key, json={"label": "x"}).status_code == 403
    assert client.delete("/api/content-types/post", headers=wildcard_key).status_code == 403
    assert client.post("/api/content-types/import", headers=wildcard_key, json={}).status_code == 403
    assert client.get("/api/content-types/export", headers=wildcard_key).status_code == 403
    assert client.get("/api/content-types/post/dependencies", headers=wildcard_key).status_code == 403
    assert client.put("/api/content-types/post?dry_run=true", headers=wildcard_key, json={}).status_code == 403


def optional_type(name="optional_type"):
    return {
        "name": name,
        "label": "Optional type",
        "fields": [
            {"name": "title", "type": "text", "label": "Title", "required": True},
            {"name": "count", "type": "number", "label": "Count"},
            {"name": "day", "type": "date", "label": "Day"},
            {"name": "moment", "type": "datetime", "label": "Moment"},
            {"name": "choice", "type": "select", "label": "Choice", "options": ["one", "two"]},
        ],
    }


def test_optional_fields_can_be_empty_on_create_and_cleared_on_update(api):
    client, root = api
    create_type(client, root, optional_type())

    empty = create_content(
        client,
        root,
        "optional_type",
        "optional-empty",
        {"title": "T", "count": None, "day": "", "moment": "", "choice": ""},
    )
    assert empty.status_code == 201, empty.text
    for name in ("count", "day", "moment", "choice"):
        assert name not in empty.json()["fields"]

    filled = client.put(
        "/api/content/optional_type/optional-empty",
        headers=root,
        json={"fields": {
            "count": 3,
            "day": "2026-12-03",
            "moment": "2026-12-03T10:30:00Z",
            "choice": "one",
        }},
    )
    assert filled.status_code == 200, filled.text
    assert filled.json()["fields"]["count"] == 3
    assert filled.json()["fields"]["choice"] == "one"

    cleared = client.put(
        "/api/content/optional_type/optional-empty",
        headers=root,
        json={"fields": {"count": None, "day": None, "moment": None, "choice": None}},
    )
    assert cleared.status_code == 200, cleared.text
    for name in ("count", "day", "moment", "choice"):
        assert name not in cleared.json()["fields"]
    assert cleared.json()["fields"]["title"] == "T"

    required_empty = create_content(
        client,
        root,
        "optional_type",
        "required-empty",
        {"title": "", "count": 1},
    )
    assert required_empty.status_code == 422


def schema_type(name, fields):
    return {"name": name, "label": name.title(), "fields": fields}


def text_field(name="title"):
    return {"name": name, "type": "text", "label": name.title()}


def test_content_type_create_rejects_duplicate_fields_and_bad_select_options(api):
    client, root = api

    duplicate = schema_type("duplicate_fields", [text_field("title"), text_field("title")])
    assert client.post("/api/content-types", headers=root, json=duplicate).status_code == 422

    bad_selects = [
        {"name": "choice", "type": "select", "label": "Choice"},
        {"name": "choice", "type": "select", "label": "Choice", "options": []},
        {"name": "choice", "type": "select", "label": "Choice", "options": ["one", ""]},
        {"name": "choice", "type": "select", "label": "Choice", "options": ["one", "one"]},
    ]
    for index, select_field in enumerate(bad_selects):
        payload = schema_type(f"bad_select_{index}", [text_field(), select_field])
        response = client.post("/api/content-types", headers=root, json=payload)
        assert response.status_code == 422, (index, response.text)

    relation_without_type = schema_type(
        "any_relation",
        [text_field(), {"name": "related", "type": "relation", "label": "Related"}],
    )
    created = client.post("/api/content-types", headers=root, json=relation_without_type)
    assert created.status_code == 201, created.text


def test_content_type_update_and_import_validate_field_schema(api):
    client, root = api
    create_type(client, root, schema_type("editable", [text_field()]))

    duplicate_update = client.put(
        "/api/content-types/editable",
        headers=root,
        json={"fields": [text_field("title"), text_field("title")]},
    )
    assert duplicate_update.status_code == 422

    bad_select_update = client.put(
        "/api/content-types/editable",
        headers=root,
        json={"fields": [{"name": "choice", "type": "select", "label": "Choice", "options": []}]},
    )
    assert bad_select_update.status_code == 422

    invalid_import = {
        "bad_import": {
            "label": "Bad import",
            "fields": [text_field("title"), text_field("title")],
        }
    }
    response = client.post("/api/content-types/import", headers=root, json=invalid_import)
    assert response.status_code == 422

    invalid_select_import = {
        "bad_select_import": {
            "label": "Bad select import",
            "fields": [{"name": "choice", "type": "select", "label": "Choice", "options": ["one", "one"]}],
        }
    }
    response = client.post("/api/content-types/import", headers=root, json=invalid_select_import)
    assert response.status_code == 422

def test_content_type_metadata_is_preserved_when_omitted_and_cleared_by_null(api):
    client, root = api
    create_type(
        client,
        root,
        {
            "name": "metadata_type",
            "label": "Metadata type",
            "description": "Initial description",
            "icon": "📝",
            "fields": [text_field()],
        },
    )

    partial = client.put(
        "/api/content-types/metadata_type", headers=root, json={"label": "Renamed"}
    )
    assert partial.status_code == 200, partial.text
    assert partial.json()["description"] == "Initial description"
    assert partial.json()["icon"] == "📝"

    cleared = client.put(
        "/api/content-types/metadata_type",
        headers=root,
        json={"description": None, "icon": None},
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["description"] is None
    assert cleared.json()["icon"] is None


def test_dry_run_and_import_are_atomic_for_nested_translations_and_schemas(api):
    client, root = api
    rows = {
        "name": "rows", "type": "array", "label": "Rows",
        "item": {"children": [text_field("caption")]},
    }
    definition = schema_type("guide", [text_field(), rows])
    create_type(client, root, definition)
    assert create_content(client, root, "guide", "intro", {"title": "Intro"}).status_code == 201
    assert client.post("/api/i18n/locales", headers=root, json={
        "code": "ru", "name": "Russian", "native_name": "Русский",
    }).status_code == 201
    assert client.post("/api/i18n/content/guide/intro/translations", headers=root, json={
        "locale_code": "ru", "status": "review", "fields": {
            "rows": [{"caption": "Подпись"}],
        },
    }).status_code == 201

    other = schema_type("related", [text_field()])
    payload = {"related": other, "guide": definition}
    rows["item"]["children"] = [text_field("replacement")]
    api_url = "/api/content-types"
    preview = client.post(f"{api_url}/import?dry_run=true", headers=root, json=payload)
    assert preview.status_code == 200, preview.text
    assert not preview.json()["compatible"]
    result = preview.json()["changes"][1]
    assert result["records"] == result["translations"] == 1
    assert result["blocked_records"] == 0 and result["blocked_translations"] == 1
    assert result["examples"][0]["field"] == "rows.0.caption"
    assert result["examples"][0]["locale"] == "ru"

    for response in (
        client.post(f"{api_url}/import", headers=root, json=payload),
        client.put(f"{api_url}/guide", headers=root, json=definition),
    ):
        assert response.status_code == 409
        assert response.json()["detail"]["changes"][-1] == result
    assert client.get(f"{api_url}/related", headers=root).status_code == 404
    current = client.get(f"{api_url}/guide", headers=root).json()
    assert current["fields"][1]["item"]["children"][0]["name"] == "caption"
    assert current["updated_at"] == result["updated_at"]

    rows["item"]["children"].append(text_field("caption"))
    check = client.put(f"{api_url}/guide?dry_run=true", headers=root, json=definition)
    assert check.json()["compatible"]
    assert client.get(f"{api_url}/guide", headers=root).json() == current
    assert client.post(f"{api_url}/import", headers=root, json=payload).status_code == 200
    assert client.get(f"{api_url}/related", headers=root).status_code == 200
    deps = client.get(f"{api_url}/guide/dependencies", headers=root).json()["changes"][0]
    assert deps["blocked_records"] == deps["blocked_translations"] == 1


def test_references_in_nested_fields_and_scalar_arrays_block_removal(api):
    client, root = api
    url = "/api/content-types"
    field = {"name": "related", "type": "relation", "label": "Related", "relation_type": "guide"}
    links = {"name": "links", "type": "array", "label": "Links",
             "item": {"type": "relation", "relation_type": "guide"}}
    cards = {"name": "cards", "type": "array", "label": "Cards", "item": {"children": [field, links]}}
    section = {"name": "section", "label": "Section", "children": [cards]}
    schema = schema_type("catalog", [
        {"name": "layout", "type": "blocks", "label": "Layout", "block_types": [section]},
    ])
    payload = {"catalog": schema}
    invalid = client.post(f"{url}/import", headers=root, json=payload)
    assert invalid.status_code == 409
    assert invalid.json()["detail"]["changes"][0]["blocked_references"] == 2
    # A relation may point to a type appearing later in the same import.
    payload["guide"] = schema_type("guide", [text_field()])
    assert client.post(f"{url}/import", headers=root, json=payload).status_code == 200
    check = client.get(f"{url}/guide/dependencies", headers=root).json()
    assert check["compatible"] is False
    change = check["changes"][0]
    assert change["references"] == change["blocked_references"] == 2
    assert {item["field"] for item in change["examples"]} == {
        "layout.section.cards[].related", "layout.section.cards[].links[]",
    }
    assert {item["type"] for item in change["examples"]} == {"catalog"}
    blocked = client.delete(f"{url}/guide", headers=root)
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["changes"] == check["changes"]
    assert client.delete(f"{url}/catalog", headers=root).status_code == 204
    assert client.get(f"{url}/guide/dependencies", headers=root).json()["compatible"]
    assert client.delete(f"{url}/guide", headers=root).status_code == 204


def test_review_staleness_is_checked_again_when_applying_changes(api):
    client, root = api
    url = "/api/content-types/guide"
    schema = schema_type("guide", [text_field()])
    initial = create_type(client, root, schema)
    version = {"expected_updated_at": initial["updated_at"]}
    draft = {"fields": [text_field(), {**text_field("note"), "required": True}]}
    result = client.put(url, headers=root, params={**version, "dry_run": True}, json=draft)
    assert result.json()["compatible"] and result.json()["changes"][0]["records"] == 0
    assert client.get(f"{url}/dependencies", headers=root).json()["compatible"]
    # New data invalidates the preview even without a change in schema revision.
    assert client.post("/api/content/guide", headers=root, json={
        "status": "published", "slug": "intro", "fields": {"title": "First"},
    }).status_code == 201
    assert client.put(url, headers=root, params=version, json=draft).status_code == 409
    assert client.delete(url, headers=root, params=version).status_code == 409
    assert client.get("/api/content/guide/intro").status_code == 200
    assert client.put("/api/content/guide/intro", headers=root, json={"fields": {"title": "Revised"}}).is_success
    # A concurrent schema edit also invalidates a previously safe metadata change.
    assert client.put(url, headers=root, params=version, json={"label": "New name"}).is_success
    for result in (
        client.put(url, headers=root, params=version, json={"label": "Old name"}),
        client.delete(url, headers=root, params=version),
        client.post("/api/content-types/import", headers=root, json={"guide": {**schema, **version}}),
    ):
        assert result.status_code == 409 and result.json()["detail"]["code"] == "schema_changed"
    assert client.get(url, headers=root).json()["label"] == "New name"


def test_plugin_fields_participate_in_dependency_checks(api, monkeypatch):
    client, root = api
    create_type(client, root, schema_type("guide", [text_field()]))
    field = {"name": "link", "type": "relation", "label": "Link", "relation_type": "guide"}
    rows = {"name": "cards", "type": "array", "label": "Cards", "item": {"children": [field]}}

    async def plugins(session):
        # Enabled plugins expose raw manifests, which can omit the default object item type.
        return [Plugin(slug="cards", manifest={"fields": {"page": [rows]}}, updated_at=datetime.now(UTC))]

    monkeypatch.setattr(schema_api, "active_plugins", plugins)
    response = client.delete("/api/content-types/guide", headers=root)
    assert response.status_code == 409
    change = response.json()["detail"]["changes"][0]
    assert change["references"] == change["blocked_references"] == 1
    assert change["examples"][0]["type"] == "page"
    assert change["examples"][0]["field"] == "cards[].link"


def test_tightening_select_options_preserves_nonempty_scalar_values(api):
    client, root = api
    url = "/api/content-types/product"
    schema = product_type()
    create_type(client, root, schema)
    assert create_content(client, root, "product", "desk", valid_product_fields()).is_success
    schema["fields"][3]["options"] = ["other"]
    report = client.put(url + "?dry_run=true", headers=root, json=schema).json()
    assert not report["compatible"]
    assert report["changes"][0]["examples"][0]["field"] == "mode"
    schema["fields"][3]["options"].append("draft")
    schema["fields"].pop(2)  # false must not be mistaken for an empty value
    rejected = client.put(url, headers=root, json=schema)
    assert rejected.status_code == 409
    assert rejected.json()["detail"]["changes"][0]["examples"][0]["field"] == "in_stock"


def test_schema_only_manager_cannot_read_draft_slugs_or_values(api):
    client, root = api
    create_type(client, root, schema_type("guide", [text_field()]))
    assert create_content(client, root, "guide", "secret-slug", {"title": "Secret text"}).is_success
    role = create_role(client, root, "schema", ["content_types:manage"])
    _, manager = as_user(client, root, "designer", role)
    url = "/api/content-types/guide"
    for result in (
        client.get(url + "/dependencies", headers=manager),
        client.put(url + "?dry_run=true", headers=manager, json={"fields": [text_field("note")]}),
    ):
        assert result.status_code == 200 and result.json()["changes"][0]["blocked_records"] == 1
        assert "secret-slug" not in result.text and "Secret text" not in result.text


def test_concurrent_type_delete_and_content_create_cannot_leave_an_orphan(api, monkeypatch):
    client, root = api
    create_type(client, root, schema_type("guide", [text_field()]))
    sqlite = get_settings().database_url.startswith("sqlite")
    reading, deleting, release = threading.Event(), threading.Event(), threading.Event()
    before_save = content_api.plugins_before_save
    registry = schema_api.registry

    async def pause_writer(*args, **kwargs):
        result = await before_save(*args, **kwargs)
        reading.set()  # the schema was already read
        assert await asyncio.to_thread(release.wait, 20)
        return result

    async def enter_delete(*args, **kwargs):
        if kwargs.get("lock"):
            deleting.set()
        return await registry(*args, **kwargs)

    monkeypatch.setattr(content_api, "plugins_before_save", pause_writer)
    monkeypatch.setattr(schema_api, "registry", enter_delete)
    with ThreadPoolExecutor(max_workers=2) as pool:
        writer = pool.submit(create_content, client, root, "guide", "intro", {"title": "Intro"})
        try:
            assert reading.wait(20)
            deletion = pool.submit(client.delete, "/api/content-types/guide", headers=root)
            assert deleting.wait(20)
            if sqlite:
                # SQLite can delete during a plugin hook. PostgreSQL waits for FOR SHARE.
                assert deletion.result(timeout=20).status_code == 204
        finally:
            release.set()
        creation = writer.result(timeout=20)
        removal = deletion.result(timeout=20)
    if sqlite:
        assert creation.status_code == 409 and creation.json()["detail"]["code"] == "schema_changed"
        create_type(client, root, schema_type("guide", [text_field()]))
        assert client.get("/api/content/guide/intro", headers=root).status_code == 404
    else:
        assert creation.status_code == 201 and removal.status_code == 409
        assert removal.json()["detail"]["changes"][0]["blocked_records"] == 1
