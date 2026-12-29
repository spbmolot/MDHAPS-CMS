"""Transfer a portable site profile over REST. Import is a dry run unless --apply."""
import argparse
import json
import os
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import httpx
from fastapi import HTTPException

from app.schemas.site_profile import SiteSettings, ThemeSettingsUpdate
from app.services.block_identity import resume_fields
from app.services.content_types import stored_fields, validate_type_definition
from app.services.publication import (
    ContentCreate,
    SectionInput,
    release_schedule,
    requires_publisher,
    requires_release,
    section_schema_from_definition,
    validate_fields_or_422,
    validate_section,
)
from app.services.themes import BlockSupport, block_support

PORTABLE = {"siteName", "siteDescription", "language", "timezone", "postsPerPage"}
Record = dict[str, Any]
Schemas = dict[str, Record]


def request(client: httpx.Client, method: str, path: str, data: object = None) -> Any:
    response = client.request(method, "/api/" + path, json=data)
    if not response.is_success:
        raise ValueError(f"{method} {path}: {response.status_code} {response.text[:500]}")
    return response.json()


def export_site(client: httpx.Client) -> Record:
    settings = request(client, "GET", "admin/settings")
    presentation = request(client, "GET", "settings/theme")
    types = request(client, "GET", "content-types/export")
    sections = request(client, "GET", "sections")
    return {
        "version": 1,
        "theme": presentation.pop("theme"),
        "settings": {k: v for k, v in settings.items() if k in PORTABLE},
        "presentation": presentation,
        "types": {
            name: {k: row[k] for k in ("label", "description", "icon", "fields")}
            for name, row in types.items()
        },
        "sections": [{"name": row["name"], "block": row["block"]} for row in sections],
    }


def _same_json(left: object, right: object) -> bool:
    # Equality of dicts alone would accept a changed boolean as 0 or 1.
    return json.dumps(left, sort_keys=True, allow_nan=False) == json.dumps(
        right, sort_keys=True, allow_nan=False
    )


def _schema(name: str, raw: Record) -> Record:
    definition = validate_type_definition(name, raw)
    return {
        "label": definition.label,
        "description": definition.description,
        "icon": definition.icon,
        "fields": stored_fields(definition.fields),
    }


def _page_variants(blocks: Record) -> Iterator[str]:
    for variant in blocks.get("block_types") or []:
        yield variant["name"]
        if variant["name"] == "container":
            nested = next(f for f in variant["children"] if f["name"] == "blocks")
            yield from _page_variants(nested)


def _plan_types(client: httpx.Client, definitions: Schemas) -> tuple[Schemas, Schemas]:
    stored = request(client, "GET", "content-types/export")
    types = {}
    schemas = {}
    for name, raw in definitions.items():
        schemas[name] = _schema(name, raw)
        # The API checks this version again under its schema lock on apply.
        types[name] = {"expected_updated_at": stored.get(name, {}).get("updated_at"), **raw}
    preview = request(client, "POST", "content-types/import?dry_run=true", types)
    if not preview["compatible"]:
        raise ValueError(f"Incompatible schema: {preview['changes']}")
    changed = any(
        name not in stored or not _same_json(schema, _schema(name, stored[name]))
        for name, schema in schemas.items()
    )
    return schemas, types if changed else {}


def _plan_entries(
    client: httpx.Client,
    content: Iterable[Record],
    schemas: Schemas,
    theme: BlockSupport,
    resume: bool,
) -> tuple[list[ContentCreate], int]:
    entries: list[ContentCreate] = []
    seen: set[str] = set()
    matched = 0
    for raw in content:
        entry = ContentCreate.model_validate(raw)
        kind = entry.content_type_id
        if not kind or kind not in schemas:
            raise ValueError("Invalid content type")
        path = f"content/{kind}/{entry.slug}"
        if path in seen:
            raise ValueError(f"Cannot create {path}: duplicate entry in input")
        seen.add(path)
        publish_at, unpublish_at = release_schedule(
            entry.status, entry.publish_at, entry.unpublish_at
        )
        fields = validate_fields_or_422(schemas[kind], entry.fields)
        if kind == "page" and requires_release(entry.status, publish_at):
            theme.check_page(entry.slug, fields)

        response = client.get("/api/" + path)
        if response.status_code == 404:
            entries.append(entry)
            continue
        if response.status_code != 200 or not resume:
            raise ValueError(f"Cannot create {path}: GET returned {response.status_code}")

        # A lost POST response is indistinguishable from a successful create.
        # Compare all writable fields, including server defaults and UTC times.
        saved = response.json()
        expected = entry.model_copy(
            update={"fields": fields, "publish_at": publish_at, "unpublish_at": unpublish_at}
        )
        saved["fields"] = resume_fields(schemas[kind], fields, saved["fields"])
        if saved["version"] != 1 or not _same_json(
            ContentCreate.model_validate(saved).model_dump(mode="json"),
            expected.model_dump(mode="json"),
        ):
            raise ValueError(f"Cannot resume {path}: existing entry differs or was edited")
        matched += 1
    return entries, matched


def import_site(
    client: httpx.Client,
    profile: Record,
    *,
    apply: bool = False,
    content: Iterable[Record] = (),
    resume: bool = False,
) -> Record:
    if profile["version"] != 1 or set(profile["settings"]) - PORTABLE:
        raise ValueError("Unsupported profile version or non-portable settings")
    # Older APIs ignore unknown query flags on PUT /themes/active. Probe the
    # section endpoint first so dry runs cannot activate a theme on such a site.
    existing = {s["name"]: s["block"] for s in request(client, "GET", "sections")}
    theme = {"name": profile["theme"]}
    themes = request(client, "PUT", "themes/active?dry_run=true", theme)
    target = next((t for t in themes["themes"] if t["name"] == theme["name"]), None)
    if not target or "reservedSlugs" not in target:
        raise ValueError("Cannot verify theme routes. Check the target API and theme version.")
    support = block_support(theme["name"], target)
    current = request(client, "GET", "admin/settings")
    settings = SiteSettings.model_validate({**current, **profile["settings"]}).model_dump()
    presentation = ThemeSettingsUpdate.model_validate(profile["presentation"]).model_dump(
        exclude_none=True, exclude_unset=True
    )
    schemas, types = _plan_types(client, profile["types"])
    schema = section_schema_from_definition(schemas.get("page"))
    if schema:
        blocks = schema["fields"][0]
        missing = set(_page_variants(blocks)) - set(support.pageBlocks)
        if missing:
            raise ValueError(f"Unsupported page blocks: {sorted(missing)}")
    sections = []
    for raw in profile.get("sections", []):
        section = SectionInput.model_validate(raw)
        normalized = validate_section(schema, section.block)
        if section.name in existing and not _same_json(existing[section.name], normalized):
            raise ValueError(f"Section name conflict: {section.name}")
        if section.name not in existing:
            sections.append(section.model_dump())
            existing[section.name] = normalized

    entries, matched = _plan_entries(client, content, schemas, support, resume)
    required = {"content:write"} if sections else set()
    for entry in entries:
        required.add("content:write:own")
        if requires_publisher(entry.status, entry.publish_at, entry.unpublish_at):
            required.add("content:publish")
    if required:
        missing = required.difference(request(client, "GET", "auth/me")["permissions"])
        if missing:
            raise ValueError(f"Missing import permissions: {sorted(missing)}")

    changes: list[tuple[str, str, Record]] = []
    if types:
        changes.append(("POST", "content-types/import", types))
    switching = themes["active"] != theme["name"]
    if switching:
        changes.append(("PUT", "themes/active", theme))
    displayed = request(client, "GET", "settings/theme")
    if switching or any(displayed.get(k) != v for k, v in presentation.items()):
        if "globalStyles" in presentation:
            if "globalStyles" not in displayed:
                raise ValueError("Target API does not support global styles")
            presentation["expectedTheme"] = theme["name"]
            if not switching:
                presentation["expectedGlobalStyles"] = displayed["globalStyles"]
        changes.append(("PUT", "settings/theme", presentation))
    if settings != current:
        changes.append(("POST", "admin/settings", settings))
    # Content is created last. A different profile after that point indicates
    # an intervening edit or a different input, not an unfinished earlier step.
    if matched and changes:
        raise ValueError("Cannot resume: site profile differs from the imported profile")
    changes.extend(("POST", "sections", section) for section in sections)
    changes.extend(
        (
            "POST",
            f"content/{entry.content_type_id}",
            entry.model_dump(mode="json", exclude_none=True),
        )
        for entry in entries
    )
    if apply:
        for method, path, data in changes:
            request(client, method, path, data)
    return {
        "applied": apply,
        "types": list(schemas),
        "theme": theme["name"],
        "new_sections": len(sections),
        "new_entries": len(entries),
        "matched_entries": matched,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["export", "import"])
    parser.add_argument("file", type=Path)
    parser.add_argument("--url", required=True, help="API origin without /api")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--resume", action="store_true", help="Skip identical, unedited entries")
    parser.add_argument("--content", type=Path, help="Optional initial entries (create only)")
    args = parser.parse_args()
    if args.action == "export" and (args.apply or args.content or args.resume):
        parser.error("--apply, --content and --resume are import options")
    token = os.getenv("MDHAPS_TOKEN")
    if not token:
        parser.error("Set MDHAPS_TOKEN to an administrator access token")
    with httpx.Client(
        base_url=args.url, headers={"Authorization": f"Bearer {token}"}, timeout=60
    ) as client:
        if args.action == "export":
            profile = export_site(client)
            with args.file.open("x", encoding="utf-8") as target:
                json.dump(profile, target, indent=2, ensure_ascii=False)
        else:
            profile = json.loads(args.file.read_text(encoding="utf-8"))
            content = json.loads(args.content.read_text(encoding="utf-8")) if args.content else []
            print(
                import_site(client, profile, content=content, apply=args.apply, resume=args.resume)
            )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, HTTPException, httpx.HTTPError) as error:
        raise SystemExit(str(error)) from error
