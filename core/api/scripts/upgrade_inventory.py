"""Local metadata for the upgrade forecast. Never import a theme or execute a plugin."""

import json
import os
import re
from collections import Counter
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import func, select

from app.api.content_types import overlay
from app.db.core_models import Content
from app.db.models import (
    ContentTranslation,
    ContentType,
    EditorialRevision,
    Locale,
    Plugin,
    SandboxEntry,
    Section,
)
from app.services.content_types import (
    default_content_types,
    get_content_types_file,
    validate_type_definition,
)
from app.services.extension_contract import contract_version, satisfies, validate_requirements
from app.services.plugins import _manifest_error
from app.services.themes import block_support, load_theme_settings, preview_routes, themes_dir


def identifier(value):
    """Never render field values, paths, URLs, arbitrary errors or manifest labels."""
    return (
        value
        if isinstance(value, str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,99}", value)
        else None
    )


def read_object(path):
    try:
        if path.is_file() and not path.is_symlink():
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except (OSError, ValueError, RecursionError):
        pass
    return None


def manifests(root, name):
    if not root.is_dir():
        return {}
    return {
        folder.name: read_object(folder / name)
        for folder in sorted(root.iterdir())
        if folder.is_dir() and not folder.is_symlink() and (folder / name).exists()
    }


def extension(report, kind, name, data, active, version):
    """Compatibility is a forecast using the running tool's capability vocabulary."""
    state = "declared"
    mismatches = []
    if not isinstance(data, dict):
        state = "manifest_unreadable"
    else:
        required = data.get("requires", {})
        component = "sdk" if kind == "theme" else "pluginApi"
        target = {key: report["target"][key] for key in ("cms", "api", component)}
        try:
            validate_requirements(kind, data, target)
        except HTTPException:
            state = "incompatible"
            if isinstance(required, dict):
                for key, value in required.items():
                    try:
                        validate_requirements(kind, {"requires": {key: value}}, target)
                    except HTTPException:
                        mismatches.append(
                            key if key in {*target, "capabilities", "mdhaps"} else "unknown"
                        )
            if "mdhapsVersion" in data and not satisfies(
                contract_version("cms", target["cms"]), data["mdhapsVersion"]
            ):
                mismatches.append("mdhapsVersion")
        else:
            if not ({"cms", "mdhaps"} & required.keys() or "mdhapsVersion" in data):
                state = "version_unknown"
            if "mdhaps" in required or "mdhapsVersion" in data:
                report["warnings"].append(
                    {"code": "legacy_requirement", "extension": identifier(name)}
                )
    if state != "declared":
        group = (
            "warnings" if not active else ("unknowns" if state == "version_unknown" else "blockers")
        )
        report[group].append({"code": f"{kind}_{state}", "extension": identifier(name)})
    return {
        "name": identifier(name),
        "active": active,
        "compatibility": state,
        "version": version if isinstance(version, str) and satisfies(version, version) else None,
        "mismatches": sorted(set(mismatches)),
    }


async def inspect_extensions(conn, cfg, usable, report):
    try:
        active = load_theme_settings(cfg, writing=True)["active"]
    except HTTPException:
        report["blockers"].append({"code": "theme_settings_invalid"})
        active = ""
    installed = manifests(themes_dir(cfg), "theme.json")
    if active not in installed:
        report["blockers"].append({"code": "active_theme_missing"})
    report["themes"] = []
    for name, manifest in installed.items():
        entry = extension(
            report, "theme", name, manifest, name == active, (manifest or {}).get("version")
        )
        report["themes"].append(entry)
        if manifest is None:
            continue
        for key in ("locales", "reservedSlugs", "pageBlocks"):
            items = manifest.get(key, [])
            if (
                not isinstance(items, list)
                or any(not isinstance(item, str) or not item.strip() for item in items)
                or len(set(items)) != len(items)
            ):
                group = "blockers" if name == active else "warnings"
                report[group].append(
                    {"code": "invalid_theme_list", "theme": identifier(name), "field": key}
                )
        support = block_support(name, manifest)
        entry["page_blocks"] = sorted({identifier(key) for key in support.pageBlocks} - {None})
        if not isinstance(manifest.get("previewRoutes", {}), dict) or manifest.get(
            "previewRoutes", {}
        ) != preview_routes(manifest):
            report["warnings"].append(
                {"code": "unsupported_preview_route", "theme": identifier(name)}
            )
    support = block_support(active, installed.get(active)) if installed.get(active) else None

    if "locales" in usable:
        locales = (
            await conn.execute(
                select(Locale.code, Locale.is_default).where(Locale.is_active).order_by(Locale.code)
            )
        ).all()
        report["active_locales"] = len(locales)
        if locales and sum(bool(row.is_default) for row in locales) != 1:
            report["blockers"].append({"code": "default_locale_invalid"})
        if support and support.locales:
            absent = sum(row.code not in support.locales for row in locales)
            if absent:
                report["warnings"].append({"code": "unsupported_locales", "count": absent})

    # PLUGINS_DIR can belong to a different host. Only compare files if explicitly supplied.
    root = os.environ.get("PLUGINS_DIR")
    local = manifests(Path(root), "plugin.json") if root else {}
    report["plugin_files_checked"] = bool(root and Path(root).is_dir())
    if root and not report["plugin_files_checked"]:
        report["unknowns"].append({"code": "plugin_directory_unavailable"})
    report["plugins"] = []
    enabled = []
    if "plugins" in usable:
        rows = await conn.execute(
            select(
                Plugin.slug,
                Plugin.version,
                Plugin.is_enabled,
                Plugin.is_available,
                Plugin.manifest,
                Plugin.load_error.is_not(None).label("failed"),
                Plugin.updated_at,
                Plugin.last_enabled_at,
            ).order_by(Plugin.slug)
        )
        for plugin in rows:
            name = identifier(plugin.slug)
            active = plugin.is_enabled
            group = "blockers" if active else "warnings"
            data = plugin.manifest
            entry = extension(report, "plugin", plugin.slug, data, active, plugin.version)
            report["plugins"].append(entry)
            if root:
                disk = local.pop(plugin.slug, None)
                if (
                    not disk
                    or disk.get("version") != plugin.version
                    or disk.get("slug") != plugin.slug
                    or any(
                        disk.get(key) != (data or {}).get(key)
                        for key in ("requires", "mdhapsVersion")
                        if isinstance(data, dict)
                    )
                ):
                    report[group].append({"code": "plugin_files_differ", "extension": name})
            if not plugin.is_available or plugin.failed:
                report[group].append({"code": "plugin_unavailable", "extension": name})
                continue
            if active and isinstance(data, dict):
                try:
                    invalid = bool(_manifest_error(data))
                except (AttributeError, KeyError, TypeError, ValueError):
                    invalid = True
                if invalid:
                    report["blockers"].append(
                        {"code": "plugin_manifest_invalid", "extension": name}
                    )
                else:
                    enabled.append(plugin)
    if enabled and not root:
        report["unknowns"].append({"code": "enabled_plugin_files_not_checked"})
    if enabled and not report["integrations"]["configured"]["plugin_host"]:
        report["blockers"].append({"code": "enabled_plugins_without_host"})
    for name, data in local.items():
        entry = extension(report, "plugin", name, data, False, (data or {}).get("version"))
        entry["registered"] = False
        report["plugins"].append(entry)
        report["warnings"].append({"code": "plugin_unregistered", "extension": identifier(name)})
    return support, enabled


async def definitions(conn, cfg, usable, plugins, report):
    result = {}
    if "content_types" in usable:
        for row in await conn.execute(
            select(ContentType.name, ContentType.fields, ContentType.label)
        ):
            result[row.name] = {"fields": row.fields, "label": row.label}
    old = get_content_types_file(cfg)
    if old.exists():
        legacy = read_object(old)
        if legacy is None:
            report["blockers"].append({"code": "legacy_schema_unreadable"})
        else:
            for key, raw in legacy.items():
                if key not in result:
                    result[key] = raw
                    report["warnings"].append(
                        {"code": "legacy_schema_pending", "kind": identifier(key)}
                    )
    # Unlike the API's normal startup, never insert missing defaults.
    for key, raw in default_content_types().items():
        result.setdefault(key, raw)
    types = {}
    for key, raw in result.items():
        try:
            validate_type_definition(key, raw)
            types[key] = raw
        except (ValueError, TypeError):
            report["blockers"].append({"code": "invalid_content_type", "kind": identifier(key)})
    for plugin in plugins:
        try:
            combined = overlay(types, [plugin])
            for key, value in combined.items():
                validate_type_definition(key, value)
            types = combined
        except (TypeError, ValueError, AttributeError, KeyError):
            report["blockers"].append(
                {"code": "plugin_schema_invalid", "extension": identifier(plugin.slug)}
            )
    return types


class PageBlocks:
    def __init__(self, theme, types):
        self.theme = theme
        self.counts = Counter()
        self.errors = Counter()
        self.fields = types.get("page", {}).get("fields", [])
        self.scanned = Counter()

    def collect(self, blocks, schema, group, depth=0):
        if not isinstance(blocks, list) or depth > 4:
            self.errors[(group, "invalid_block_tree")] += 1
            return
        variants = {
            block["name"]: block["children"]
            for field in schema
            if field["name"] == "blocks" and field["type"] == "blocks"
            for block in field["block_types"]
        }
        for block in blocks:
            kind = identifier(block.get("type")) if isinstance(block, dict) else None
            if not kind:
                self.errors[(group, "invalid_block_tree")] += 1
                continue
            self.counts[kind] += 1
            if kind not in variants:
                self.errors[(group, "undeclared_page_block")] += 1
            if kind == "container":
                self.collect(block.get("blocks"), variants.get(kind, []), group, depth + 1)

    def check(self, fields, slug, group):
        self.scanned[group] += 1
        if not isinstance(fields, dict):
            self.errors[(group, "invalid_page_fields")] += 1
            return
        if fields.get("blocks") is not None:
            self.collect(fields["blocks"], self.fields, group)
        if self.theme:
            try:
                self.theme.check_page(slug, fields)
            except HTTPException:
                self.errors[(group, "page_not_renderable")] += 1

    async def scan(self, conn, usable, report):
        # Bound memory even on a million translations. Skip non-page records in SQL.
        base = Content.content_type_id == "page"
        if "content" in usable:
            query = select(Content.fields, Content.slug, Content.status, Content.publish_at).where(
                base
            )
            async for fields, slug, status, scheduled in await conn.stream(
                query.execution_options(yield_per=200)
            ):
                group = "live" if status == "published" else "scheduled" if scheduled else "draft"
                self.check(fields, slug, group)
            if "content_translations" in usable:
                query = (
                    select(
                        ContentTranslation.fields,
                        Content.slug,
                        Content.status,
                        ContentTranslation.status,
                        Content.publish_at,
                    )
                    .join(Content, Content.id == ContentTranslation.content_id)
                    .where(base)
                )
                async for fields, slug, source, status, scheduled in await conn.stream(
                    query.execution_options(yield_per=200)
                ):
                    group = "draft"
                    if status == "published" and (source == "published" or scheduled):
                        group = "translation" if source == "published" else "scheduled"
                    self.check(fields, slug, group)
            if "editorial_revisions" in usable:
                query = (
                    select(EditorialRevision.data, Content.slug, EditorialRevision.state)
                    .join(Content, Content.id == EditorialRevision.content_id)
                    .where(
                        base,
                        EditorialRevision.state.not_in(("published", "discarded", "superseded")),
                    )
                )
                async for data, slug, state in await conn.stream(
                    query.execution_options(yield_per=100)
                ):
                    group = "scheduled" if state == "scheduled" else "revision"
                    self.check(data.get("fields") if isinstance(data, dict) else None, slug, group)
                    parts = data.get("translations", {}) if isinstance(data, dict) else {}
                    if isinstance(parts, dict):
                        for part in parts.values():
                            self.check(
                                part.get("fields") if isinstance(part, dict) else None, slug, group
                            )
                    else:
                        self.errors[(group, "invalid_revision")] += 1
        if "sandbox_entries" in usable:
            query = select(SandboxEntry.fields, SandboxEntry.slug).where(
                SandboxEntry.kind == "page"
            )
            async for fields, slug in await conn.stream(query.execution_options(yield_per=200)):
                self.check(fields, slug, "sandbox")
        if "page_sections" in usable:
            async for block in await conn.stream_scalars(
                select(Section.block).execution_options(yield_per=200)
            ):
                self.check({"blocks": [block]}, "", "section")
        for (group, code), count in sorted(self.errors.items()):
            severity = "blockers" if group in {"live", "translation", "scheduled"} else "warnings"
            report[severity].append({"code": code, "scope": group, "count": count})
        report["page_blocks"] = {"used": dict(self.counts), "scanned": dict(self.scanned)}


async def inspect_content(conn, cfg, usable, report, theme, plugins):
    types = await definitions(conn, cfg, usable, plugins, report)
    counts = {}
    if "content" in usable:
        query = select(Content.content_type_id, func.count()).group_by(Content.content_type_id)
        for kind, count in await conn.execute(query):
            if kind not in types:
                report["blockers"].append(
                    {"code": "unknown_content_type", "kind": identifier(kind), "count": count}
                )
            counts[kind] = count
    report["content"] = sum(counts.values()) if "content" in usable else None
    report["translations"] = (
        await conn.scalar(select(func.count()).select_from(ContentTranslation))
        if "content_translations" in usable
        else None
    )
    report["schemas"] = [
        {
            "kind": identifier(key),
            "fields": len(raw.get("fields", [])),
            "records": counts.get(key, 0),
        }
        for key, raw in sorted(types.items())
    ]
    await PageBlocks(theme, types).scan(conn, usable, report)
