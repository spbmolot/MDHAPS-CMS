"""Check active data against a proposed content type registry without rewriting it."""

from collections.abc import Iterator
from typing import Any, Literal

from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.core_models import Content
from app.db.models.translation import ContentTranslation, Locale
from app.services.content_types import COMPOSITE_TYPES, validate_content_fields

Registry = dict[str, dict[str, Any]]
Fields = list[dict[str, Any]]


class Example(BaseModel):
    type: str
    reason: Literal["required", "mismatch", "inUse", "removed", "missing"]
    field: str | None = None
    slug: str | None = None
    locale: str | None = None
    message: str


class Impact(BaseModel):
    name: str
    operation: Literal["create", "update", "delete"]
    updated_at: str | None
    records: int = 0
    translations: int = 0
    references: int = 0
    blocked_records: int = 0
    blocked_translations: int = 0
    blocked_references: int = 0
    examples: list[Example] = Field(default_factory=list)

    def example(self, **details: Any) -> None:
        if len(self.examples) < 8:
            self.examples.append(Example(**details))


class SchemaPreview(BaseModel):
    compatible: bool
    changes: list[Impact]


def _relations(fields: Fields, prefix: str = "") -> Iterator[tuple[str, str]]:
    """Walk schema paths, including relation items and fields in every block variant."""
    for field in fields:
        path = prefix + field["name"]
        if field["type"] == "array":
            field = field["item"]
            path += "[]"
        # Raw plugin manifests can omit the default item.type for object arrays.
        if field.get("type") == "relation" and field.get("relation_type"):
            yield path, field["relation_type"]
        if field.get("children"):
            yield from _relations(field["children"], path + ".")
        for block in field.get("block_types") or []:
            yield from _relations(block["children"], path + "." + block["name"] + ".")


def _lost_field(old: Fields, new: Fields, values: dict, prefix: str = "") -> str | None:
    """The normal validator preserves undeclared JSON. Do not orphan known values."""
    by_name = {field["name"]: field for field in new}
    for field in old:
        name = field["name"]
        value = values.get(name)
        if value in (None, "", [], {}):
            continue
        path = prefix + name
        after = by_name.get(name)
        if not after:
            return path
        kind = field["type"]
        if kind == "relation" and field.get("relation_type") != after.get("relation_type"):
            return path
        if kind not in COMPOSITE_TYPES:
            continue
        if kind != after["type"]:
            return path
        if kind == "object" and isinstance(value, dict):
            lost = _lost_field(field["children"], after["children"], value, path + ".")
            if lost:
                return lost
        if kind == "array" and isinstance(value, list):
            element = field["item"]
            replacement = after["item"]
            if element.get("relation_type") != replacement.get("relation_type"):
                return path
            if element.get("children") and not replacement.get("children"):
                return path
            for index, item in enumerate(value):
                if isinstance(item, dict) and element.get("children"):
                    lost = _lost_field(
                        element["children"], replacement["children"], item, f"{path}.{index}."
                    )
                    if lost:
                        return lost
        if kind == "blocks" and isinstance(value, list):
            before_blocks = {b["name"]: b["children"] for b in field["block_types"]}
            after_blocks = {b["name"]: b["children"] for b in after["block_types"]}
            for index, item in enumerate(value):
                if not isinstance(item, dict) or not isinstance(item.get("type"), str):
                    continue
                key = item["type"]
                if key in before_blocks and key in after_blocks:
                    lost = _lost_field(
                        before_blocks[key], after_blocks[key], item, f"{path}.{index}."
                    )
                    if lost:
                        return lost
    return None


def _errors(fields: Fields, values: dict, translated: bool) -> list[dict[str, str]]:
    if translated:
        # Overlays may omit fields. Type-check supplied scalar values too, without
        # treating legacy mismatches on an unchanged field as new breakage.
        fields = [
            {**f, "required": False}
            for f in fields
            if values.get(f["name"]) not in (None, "", [], {})
        ]
    return validate_content_fields({"fields": fields}, values)[1]


def _conflict(
    old: Fields, new: Fields, values: dict, translated: bool
) -> tuple[str, str, str] | None:
    errors = _errors(new, values, translated)
    if errors:
        baseline = _errors(old, values, translated)
        for error in errors:
            if error not in baseline:
                reason = "required" if "required" in error["message"] else "mismatch"
                return error["field"], reason, error["message"]
    lost = _lost_field(old, new, values)
    if lost:
        return lost, "removed", "Field still contains data or its relation target changed"
    return None


async def _scan(
    session: AsyncSession,
    impact: Impact,
    old: Fields,
    new: Fields,
    *,
    translated: bool,
    show_slugs: bool,
) -> None:
    deleting = impact.operation == "delete"
    # Fetch only current values and their identity. Old version snapshots must
    # remain available for comparison even if they cannot be restored as-is.
    stmt = select(Content.slug).where(Content.content_type_id == impact.name).order_by(Content.id)
    if translated:
        stmt = (
            stmt.join(ContentTranslation, ContentTranslation.content_id == Content.id)
            .join(Locale, Locale.id == ContentTranslation.locale_id)
            .add_columns(Locale.code)
            .order_by(Locale.code)
        )
    if deleting or old == new:
        count = await session.scalar(
            stmt.order_by(None).with_only_columns(func.count(), maintain_column_froms=True)
        )
        if translated:
            impact.translations = count
            impact.blocked_translations = count if deleting else 0
        else:
            impact.records = count
            impact.blocked_records = count if deleting else 0
        if not deleting or not show_slugs:
            return
        stmt = stmt.limit(4)
    else:
        stmt = stmt.add_columns(ContentTranslation.fields if translated else Content.fields)

    rows = await session.stream(stmt.execution_options(yield_per=100))
    async for row in rows:
        if deleting:
            field, reason, message = None, "inUse", "Content uses this type"
        else:
            if translated:
                impact.translations += 1
            else:
                impact.records += 1
            conflict = _conflict(old, new, row[-1], translated)
            if not conflict:
                continue
            field, reason, message = conflict
            if translated:
                impact.blocked_translations += 1
            else:
                impact.blocked_records += 1
        impact.example(
            type=impact.name,
            reason=reason,
            slug=row[0] if show_slugs else None,
            locale=row[1] if translated and show_slugs else None,
            field=field,
            message=message,
        )


async def preview_changes(
    session: AsyncSession,
    before: Registry,
    after: Registry,
    names: list[str],
    *,
    show_slugs: bool,
) -> SchemaPreview:
    changes = []
    incoming: dict[str, list[tuple[str, str]]] = {}
    for source, definition in after.items():
        for path, target in _relations(definition["fields"]):
            incoming.setdefault(target, []).append((source, path))
    for name in names:
        old, new = before.get(name), after.get(name)
        impact = Impact(
            name=name,
            operation="delete" if new is None else "create" if old is None else "update",
            updated_at=old["updated_at"] if old else None,
        )
        old_fields = old["fields"] if old else []
        new_fields = new["fields"] if new else []
        for source, path in incoming.get(name, ()):
            impact.references += 1
            if new is None:
                impact.blocked_references += 1
                impact.example(
                    type=source,
                    field=path,
                    reason="inUse",
                    message=f"Field references type '{name}'",
                )
        # Existing forward references are supported for legacy schemas. An edit
        # or import may not introduce a new unresolved relation.
        if old_fields != new_fields:
            for path, target in sorted(set(_relations(new_fields)) - set(_relations(old_fields))):
                if target not in after:
                    impact.references += 1
                    impact.blocked_references += 1
                    impact.example(
                        type=name,
                        field=path,
                        reason="missing",
                        message=f"Unknown relation target '{target}'",
                    )
        for translated in (False, True):
            await _scan(
                session,
                impact,
                old_fields,
                new_fields,
                translated=translated,
                show_slugs=show_slugs,
            )
        changes.append(impact)
    blocked = any(
        c.blocked_records or c.blocked_translations or c.blocked_references for c in changes
    )
    return SchemaPreview(compatible=not blocked, changes=changes)
