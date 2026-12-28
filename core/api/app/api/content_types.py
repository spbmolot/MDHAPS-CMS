"""Content Types API endpoints"""

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import ValidationError
from sqlalchemy import event, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.models.content_type import ContentType
from app.db.models.plugin import Plugin
from app.db.session import get_session
from app.security.auth import TokenData, require_permission
from app.services.audit import record_audit, request_ip
from app.services.content_types import (
    ContentTypeCreate,
    ContentTypeResponse,
    ContentTypeUpdate,
    FieldDefinition,
    ensure_content_types_initialized,
    get_stored_content_types,
    invalidate_content_type_cache,
    row_to_dict,
    stored_fields,
    upsert_type_definitions,
    validate_page_containers,
    validate_type_definition,
)
from app.services.plugins import active_plugins
from app.services.schema_impact import Registry, SchemaPreview, preview_changes

router = APIRouter()

__all__ = ["FieldDefinition", "router", "with_plugin_types"]


async def with_plugin_types(session: AsyncSession, settings: Settings) -> dict[str, dict]:
    return overlay(await get_stored_content_types(session, settings), await active_plugins(session))


def overlay(stored: Registry, plugins: list[Plugin]) -> Registry:
    """Stored types plus what enabled plugins add: whole types and extra fields.

    Stored types and fields win on a name clash. Plugin parts carry "source".
    """
    content_types = {name: dict(definition) for name, definition in stored.items()}
    for plugin in plugins:
        manifest = plugin.manifest or {}
        stamp = (plugin.last_enabled_at or plugin.updated_at).isoformat()
        for type_def in manifest.get("contentTypes", []):
            if type_def["name"] in content_types:
                continue
            content_types[type_def["name"]] = {
                "id": f"plugin:{plugin.slug}:{type_def['name']}",
                "name": type_def["name"],
                "label": type_def["label"],
                "description": type_def.get("description"),
                "icon": type_def.get("icon"),
                "fields": [{**f, "source": plugin.slug} for f in type_def.get("fields", [])],
                "created_at": stamp,
                "updated_at": stamp,
                "source": plugin.slug,
            }
        for type_name, fields in manifest.get("fields", {}).items():
            target = content_types.get(type_name)
            if target is None:
                continue
            taken = {f["name"] for f in target["fields"]}
            target["fields"] = target["fields"] + [
                {**f, "source": plugin.slug} for f in fields if f["name"] not in taken
            ]
    return content_types


def stale_schema() -> HTTPException:
    return HTTPException(status_code=409, detail={
        "code": "schema_changed",
        "message": "This content type changed. Reload the schema and review your edits.",
    })


async def type_for_write(session: AsyncSession, settings: Settings, name: str) -> dict | None:
    """Use current data even when another API process cached the previous schema."""
    await ensure_content_types_initialized(session, settings)
    stmt = select(ContentType).where(ContentType.name == name).with_for_update(read=True)
    row = await session.scalar(stmt.execution_options(populate_existing=True))
    if session.get_bind().dialect.name == "sqlite":
        # SQLite ignores FOR SHARE. Once the write has acquired SQLite's writer
        # lock, verify the revision again before the transaction can commit.
        # Do not hold the database lock while waiting for plugin callbacks.
        original = (row.id, row.updated_at) if row else None

        def check(sync_session: Session, _context: Any) -> None:
            revision = sync_session.connection().execute(
                select(ContentType.id, ContentType.updated_at).where(ContentType.name == name)
            ).one_or_none()
            if revision != original:
                raise stale_schema()

        event.listen(session.sync_session, "after_flush_postexec", check, once=True)
    stored = {name: row_to_dict(row)} if row else {}
    return overlay(stored, await active_plugins(session)).get(name)


async def registry(
    session: AsyncSession, settings: Settings, *, lock: bool
) -> tuple[dict[str, ContentType], Registry, list[Plugin]]:
    """Serialize infrequent registry edits, including new relation definitions."""
    await ensure_content_types_initialized(session, settings)
    if lock:
        if session.get_bind().dialect.name == "postgresql":
            # Allows ordinary reads but waits for content writers' FOR SHARE.
            await session.execute(text("LOCK TABLE content_types IN EXCLUSIVE MODE"))
        else:
            # A zero-row UPDATE starts an SQLite write transaction without
            # touching any data, even when authentication already issued SQL.
            await session.execute(text("UPDATE content_types SET name = name WHERE 0"))
    result = await session.scalars(select(ContentType).execution_options(populate_existing=True))
    rows = {row.name: row for row in result}
    definitions = {name: row_to_dict(row) for name, row in rows.items()}
    return rows, definitions, await active_plugins(session)


def check_compatible(preview: SchemaPreview) -> None:
    if not preview.compatible:
        raise HTTPException(status_code=409, detail={
            "code": "schema_incompatible",
            "message": "Resolve content, translation or reference conflicts before applying the schema.",
            **preview.model_dump(),
        })


def plugin_owned(content_types: dict[str, dict], name: str) -> None:
    source = content_types.get(name, {}).get("source")
    if source:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Content type '{name}' comes from plugin '{source}'; disable the plugin to remove it",
        )


def validation_error_details(error: ValidationError) -> list[dict[str, Any]]:
    """JSON-safe pydantic errors, including model-validator ValueError context."""
    return [
        {key: value for key, value in item.items() if key != "ctx"}
        for item in error.errors()
    ]


def content_type_audit_changes(before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    return {
        key: {"old": before.get(key), "new": after.get(key)}
        for key in sorted(set(before) | set(after))
        if before.get(key) != after.get(key)
    }


def editable_row(
    rows: dict[str, ContentType], before: Registry, name: str, expected_updated_at: str | None
) -> ContentType:
    plugin_owned(before, name)
    if name not in rows:
        raise HTTPException(status_code=404, detail=f"Content type '{name}' not found")
    if expected_updated_at is not None and before[name]["updated_at"] != expected_updated_at:
        raise stale_schema()
    return rows[name]


@router.get("", response_model=list[ContentTypeResponse])
async def list_content_types(
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("content_types:read")),
) -> list[ContentTypeResponse]:
    """Get all content types"""
    content_types = await with_plugin_types(session, settings)
    return [
        ContentTypeResponse(**ct)
        for ct in content_types.values()
    ]


@router.get("/export")
async def export_content_types(
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("content_types:manage")),
) -> dict[str, dict[str, Any]]:
    """Export stored types in the legacy file format {name: typeDef}."""
    return await get_stored_content_types(session, settings)


@router.post("/import")
async def import_content_types(
    payload: dict[str, dict[str, Any]],
    http_request: Request,
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("content_types:manage")),
    dry_run: bool = False,
) -> SchemaPreview | dict[str, int]:
    """Check the entire proposed registry before writing any imported definition."""
    rows, stored, plugins = await registry(session, settings, lock=not dry_run)
    overlaid = overlay(stored, plugins)
    conflicts = [name for name in payload if overlaid.get(name, {}).get("source")]
    if conflicts:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Content types owned by plugins cannot be imported: {', '.join(sorted(conflicts))}",
        )
    proposed = dict(stored)
    definitions = {}
    try:
        for name, raw in payload.items():
            if raw.get("name") not in (None, name):
                raise ValueError(f"content type key '{name}' does not match embedded name '{raw.get('name')}'")
            if "expected_updated_at" in raw and raw["expected_updated_at"] != stored.get(name, {}).get("updated_at"):
                raise stale_schema()
            definitions[name] = validate_type_definition(name, raw)
            proposed[name] = {"fields": stored_fields(definitions[name].fields)}
    except ValidationError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=validation_error_details(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)) from e
    preview = await preview_changes(
        session, overlaid, overlay(proposed, plugins), list(payload), show_slugs=current_user.can("content:read")
    )
    if dry_run:
        return preview
    check_compatible(preview)
    counts = await upsert_type_definitions(session, rows, definitions, payload)
    if counts["created"] or counts["updated"]:
        record_audit(
            session, current_user, "content_type.import", "content_type", None,
            payload={"types": list(payload), **counts}, ip=request_ip(http_request),
        )
    return {"imported": sum(counts.values()), **counts}


@router.get("/{name}", response_model=ContentTypeResponse)
async def get_content_type(
    name: str,
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("content_types:read")),
) -> ContentTypeResponse:
    """Get a content type by name"""
    content_types = await with_plugin_types(session, settings)

    if name not in content_types:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Content type '{name}' not found",
        )

    return ContentTypeResponse(**content_types[name])


@router.post("", response_model=ContentTypeResponse, status_code=status.HTTP_201_CREATED)
async def create_content_type(
    data: ContentTypeCreate,
    http_request: Request,
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("content_types:manage")),
) -> ContentTypeResponse:
    """Create a new content type"""
    _, stored, plugins = await registry(session, settings, lock=True)
    overlaid = overlay(stored, plugins)
    plugin_owned(overlaid, data.name)

    if data.name in stored:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Content type '{data.name}' already exists",
        )

    now = datetime.now(UTC)
    row = ContentType(
        name=data.name,
        label=data.label,
        description=data.description,
        icon=data.icon,
        fields=stored_fields(data.fields),
        created_at=now,
        updated_at=now,
    )
    session.add(row)
    await session.flush()
    await session.refresh(row)
    record_audit(
        session,
        current_user,
        "content_type.create",
        "content_type",
        row.id,
        payload=row_to_dict(row),
        ip=request_ip(http_request),
    )
    invalidate_content_type_cache(session)

    stored[data.name] = row_to_dict(row)
    return ContentTypeResponse(**overlay(stored, plugins)[data.name])


@router.put("/{name}")
async def update_content_type(
    name: str,
    data: ContentTypeUpdate,
    http_request: Request,
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("content_types:manage")),
    dry_run: bool = False,
    expected_updated_at: str | None = None,
) -> SchemaPreview | ContentTypeResponse:
    """Update a content type (fields added by plugins are not stored with it)"""
    rows, stored, plugins = await registry(session, settings, lock=not dry_run)
    before = overlay(stored, plugins)
    row = editable_row(rows, before, name, expected_updated_at)
    before_audit = stored[name]
    if name == "page" and data.fields is not None:
        try:
            validate_page_containers(data.fields)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    if dry_run or data.fields is not None:
        proposed = dict(stored)
        if data.fields is not None:
            proposed[name] = {**before_audit, "fields": stored_fields(data.fields)}
        preview = await preview_changes(
            session, before, overlay(proposed, plugins), [name], show_slugs=current_user.can("content:read")
        )
        if dry_run:
            return preview
        check_compatible(preview)
    if data.label is not None:
        row.label = data.label
    if "description" in data.model_fields_set:
        row.description = data.description
    if "icon" in data.model_fields_set:
        row.icon = data.icon
    if data.fields is not None:
        row.fields = stored_fields(data.fields)
    row.updated_at = datetime.now(UTC)

    await session.flush()
    await session.refresh(row)
    after_audit = row_to_dict(row)
    record_audit(
        session,
        current_user,
        "content_type.update",
        "content_type",
        row.id,
        payload={**after_audit, "changes": content_type_audit_changes(before_audit, after_audit)},
        ip=request_ip(http_request),
    )
    invalidate_content_type_cache(session)

    stored[name] = after_audit
    return ContentTypeResponse(**overlay(stored, plugins)[name])


async def deletion_impact(
    name: str, session: AsyncSession, settings: Settings, user: TokenData,
    *, lock: bool, expected_updated_at: str | None = None,
) -> tuple[ContentType, SchemaPreview]:
    rows, stored, plugins = await registry(session, settings, lock=lock)
    before = overlay(stored, plugins)
    row = editable_row(rows, before, name, expected_updated_at)
    if name in ("post", "page"):
        raise HTTPException(status_code=400, detail=f"Cannot delete built-in content type '{name}'")
    after = {key: value for key, value in before.items() if key != name}
    return row, await preview_changes(session, before, after, [name], show_slugs=user.can("content:read"))


@router.get("/{name}/dependencies")
async def get_dependencies(
    name: str,
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("content_types:manage")),
) -> SchemaPreview:
    """Preview a deletion. DELETE repeats the check in its own transaction."""
    _, preview = await deletion_impact(name, session, settings, current_user, lock=False)
    return preview


@router.delete("/{name}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_content_type(
    name: str,
    http_request: Request,
    settings: Settings = Depends(get_settings),
    session: AsyncSession = Depends(get_session),
    current_user: TokenData = Depends(require_permission("content_types:manage")),
    expected_updated_at: str | None = None,
) -> None:
    """Delete a content type"""
    row, preview = await deletion_impact(
        name, session, settings, current_user, lock=True, expected_updated_at=expected_updated_at
    )
    check_compatible(preview)

    record_audit(
        session,
        current_user,
        "content_type.delete",
        "content_type",
        row.id,
        payload=row_to_dict(row),
        ip=request_ip(http_request),
    )
    await session.delete(row)
    await session.flush()
    invalidate_content_type_cache(session)
