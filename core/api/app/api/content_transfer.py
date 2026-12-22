"""Import drafts from CMS exports and review isolated content changes."""

import json
from copy import deepcopy
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import delete, func, select, true
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.api import content
from app.api.editorial import CLOSED
from app.config import get_settings
from app.core.datetimes import utc_now
from app.db.core_models import Content
from app.db.models.content_transfer import ContentSandbox, SandboxEntry
from app.db.models.editorial import EditorialRevision
from app.db.session import get_session
from app.security.auth import TokenData, bearer_token, require_human_user, require_permission
from app.services.audit import record_audit, request_ip
from app.services.content_import import MAX_BYTES, MAX_ROWS, parse_export
from app.services.content_types import ensure_content_types_initialized, validate_content_fields
from app.services.editor_search import title_match
from app.services.publication import ContentCreate, ContentUpdate, validate_fields_or_422
from app.services.translation_state import version_differences

router = APIRouter(dependencies=[Depends(require_human_user)])
Session = Annotated[AsyncSession, Depends(get_session)]
Editor = Annotated[TokenData, Depends(require_permission("content:write"))]
Publisher = Annotated[TokenData, Depends(require_permission("content:publish"))]
Token = Annotated[str | None, Depends(bearer_token)]
Lock = Annotated[int, Field(ge=1, strict=True)]


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Pick(StrictInput):
    index: int = Field(ge=0, lt=MAX_ROWS, strict=True)
    slug: str = Field(min_length=1, max_length=255)


class ImportFile(StrictInput):
    data: str
    format: Literal["wxr", "csv", "json", "auto"] = "auto"
    selection: list[Pick] = Field(default_factory=list, max_length=MAX_ROWS)


async def _export(request: Request) -> ImportFile:
    # The JSON envelope can include escaped quotes and newlines in a UTF-8 file.
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 2 * MAX_BYTES + 128_000:
            raise HTTPException(413, "too_large")
        body.extend(chunk)
    try:
        return ImportFile.model_validate_json(body)
    except ValidationError as exc:
        raise HTTPException(422, "invalid_export") from exc


async def _prepare(session: AsyncSession, source: ImportFile):
    kind, items = await run_in_threadpool(parse_export, source.data, source.format)
    definitions = {
        name: await content.content_type_definition(session, get_settings(), name)
        for name in sorted({item["type"] for item in items if "type" in item})
    }
    for item in items:
        if "type" in item:
            _, errors = validate_content_fields(definitions[item["type"]], item["fields"])
            if errors:
                item["issue"] = "schema"
                item["errors"] = errors
    return kind, items


@router.post("/transfer/preview")
async def preview_transfer(request: Request, session: Session, user: Editor):
    kind, items = await _prepare(session, await _export(request))
    candidates = [item for item in items if "issue" not in item]
    occupied = {
        (row.content_type_id, row.slug)
        for row in await session.execute(
            select(Content.content_type_id, Content.slug).where(
                Content.content_type_id.in_(["page", "post"]),
                Content.slug.in_([item["slug"] for item in candidates]),
            )
        )
    }
    for item in candidates:
        key = item["type"], item["slug"]
        if key in occupied:
            item["issue"] = "duplicate"
        occupied.add(key)
    return {"format": kind, "items": items}


@router.post("/transfer/apply", status_code=201)
async def apply_transfer(
    request: Request, background: BackgroundTasks, session: Session, user: Editor, token: Token
):
    source = await _export(request)
    if not source.selection or len({row.index for row in source.selection}) != len(
        source.selection
    ):
        raise HTTPException(422, "invalid_selection")
    kind, items = await _prepare(session, source)
    # Treat the selection as untrusted. Rebuild every draft, ignoring source status and metadata.
    drafts = {}
    for row in source.selection:
        if row.index >= len(items) or "issue" in items[row.index]:
            raise HTTPException(422, "invalid_selection")
        item = items[row.index]
        key = item["type"], row.slug
        if key in drafts:
            raise HTTPException(409, "duplicate")
        try:
            drafts[key] = ContentCreate(slug=row.slug, fields=item["fields"])
        except ValidationError as exc:
            raise HTTPException(422, "invalid_slug") from exc

    existing = await session.execute(
        select(Content.content_type_id, Content.slug).where(
            Content.content_type_id.in_(["page", "post"]),
            Content.slug.in_([slug for _, slug in drafts]),
        )
    )
    if any((row.content_type_id, row.slug) in drafts for row in existing):
        raise HTTPException(409, "duplicate")

    imported = []
    try:
        for (name, slug), draft in drafts.items():
            saved = await content.create_content(
                name, draft, background, request, session, get_settings(), user, token
            )
            imported.append({"type": name, "slug": slug, "id": saved.id})
    except IntegrityError as exc:
        raise HTTPException(409, "duplicate") from exc
    record_audit(
        session,
        user,
        "transfer.import",
        "content",
        None,
        {"format": kind, "count": len(imported)},
        ip=request_ip(request),
    )
    return {"items": imported}


class CreateSandbox(StrictInput):
    name: str = Field(min_length=1, max_length=100)
    q: str | None = Field(default=None, max_length=200)
    expected_count: int | None = Field(default=None, ge=1, le=1000, strict=True)


class CopyVersion(StrictInput):
    lock: Lock


class SaveCopy(CopyVersion):
    fields: dict


class Selected(CopyVersion):
    id: str = Field(min_length=1, max_length=64)


class ApplyCopies(StrictInput):
    entries: list[Selected] = Field(min_length=1, max_length=100)


def _box(box: ContentSandbox) -> dict:
    return {
        "id": box.id,
        "name": box.name,
        "created_at": box.created_at,
        "created_by": box.created_by,
    }


async def _workspace(session: AsyncSession, box_id: str, *, lock: bool = False) -> ContentSandbox:
    box = await session.get(ContentSandbox, box_id, with_for_update=lock)
    if not box:
        raise HTTPException(404, "not_found")
    return box


def _size(fields) -> int:
    try:
        raw = json.dumps(fields, ensure_ascii=False, allow_nan=False)
        if "\\u0000" in raw:
            raise ValueError
        return len(raw.encode())
    except (ValueError, RecursionError) as exc:
        raise HTTPException(422, "invalid") from exc


@router.get("/sandbox")
async def list_sandboxes(session: Session, user: Editor):
    result = await session.scalars(
        select(ContentSandbox).order_by(ContentSandbox.created_at.desc(), ContentSandbox.id)
    )
    return {"items": [_box(box) for box in result]}


async def _source_filter(session: AsyncSession, q: str | None):
    if q is None:
        return true()
    if not q.strip():
        raise HTTPException(422, "empty_selection")
    return await title_match(session, q.strip(), Content.fields["title"].as_string(), Content.slug)


@router.get("/sandbox/count")
async def count_sources(
    session: Session, user: Editor, q: str | None = Query(None, max_length=200)
):
    query = select(func.count()).select_from(Content).where(await _source_filter(session, q))
    return {"count": await session.scalar(query)}


@router.post("/sandbox", status_code=201)
async def create_sandbox(body: CreateSandbox, session: Session, user: Editor):
    name = body.name.strip()
    if not name or not name.isprintable():
        raise HTTPException(422, "invalid")
    # Only omission means "all". Clearing a filter must never expand the selection.
    if "q" in body.model_fields_set and body.q is None:
        raise HTTPException(422, "empty_selection")
    source_filter = await _source_filter(session, body.q)
    # One consistent SQL statement, independent copies. No application secrets,
    # writable uploads, accounts, tokens, deliveries or public URLs are cloned.
    box = ContentSandbox(name=name, created_by=user.user_id)
    session.add(box)
    await session.flush()
    items = await session.stream(
        select(
            Content.id,
            Content.content_type_id,
            Content.slug,
            Content.status,
            Content.version,
            Content.fields,
        )
        .where(source_filter)
        .order_by(Content.id)
        .limit(1001)
        .execution_options(yield_per=50)
    )
    size = count = 0
    try:
        async for row in items:
            size += _size(row.fields)
            count += 1
            if count > 1000 or size > 16 * 1024 * 1024:
                raise HTTPException(413, "site_limit")
            session.add(
                SandboxEntry(
                    sandbox_id=box.id,
                    content_id=row.id,
                    kind=row.content_type_id,
                    slug=row.slug,
                    base_version=row.version,
                    status=row.status,
                    original=row.fields,
                    fields=deepcopy(row.fields),
                )
            )
    finally:
        await items.close()
    if not count:
        raise HTTPException(422, "empty_selection")
    if body.expected_count is not None and count != body.expected_count:
        raise HTTPException(409, "count_changed")
    record_audit(session, user, "sandbox.create", "sandbox", box.id, {"count": count})
    await session.flush()
    return _box(box)


@router.delete("/sandbox/{box_id}", status_code=204, response_class=Response)
async def remove_sandbox(box_id: str, session: Session, user: Editor):
    box = await _workspace(session, box_id, lock=True)
    if box.created_by != user.user_id and not user.can("content:publish"):
        raise HTTPException(403, "forbidden")
    await session.execute(delete(SandboxEntry).where(SandboxEntry.sandbox_id == box.id))
    await session.delete(box)
    record_audit(session, user, "sandbox.remove", "sandbox", box.id)
    return Response(status_code=204)


def _active_revision():
    return (
        select(EditorialRevision.id)
        .where(EditorialRevision.content_id == Content.id, EditorialRevision.state.not_in(CLOSED))
        .correlate(Content)
        .exists()
    )


@router.get("/sandbox/{box_id}")
async def sandbox_entries(box_id: str, session: Session, user: Editor):
    box = await _workspace(session, box_id)
    rows = await session.execute(
        select(
            SandboxEntry.id,
            SandboxEntry.kind,
            SandboxEntry.slug,
            SandboxEntry.status,
            SandboxEntry.base_version,
            SandboxEntry.lock,
            SandboxEntry.state,
            SandboxEntry.fields["title"].as_string().label("title"),
            SandboxEntry.applied_at,
            Content.version.label("live_version"),
            Content.slug.label("live_slug"),
            Content.content_type_id.label("live_kind"),
            Content.status.label("live_status"),
            Content.publish_at,
            Content.unpublish_at,
            _active_revision().label("pending"),
        )
        .select_from(SandboxEntry)
        .outerjoin(Content, Content.id == SandboxEntry.content_id)
        .where(SandboxEntry.sandbox_id == box.id)
        .order_by(SandboxEntry.kind, SandboxEntry.slug)
    )
    return {
        **_box(box),
        "items": [
            {
                "id": r.id,
                "kind": r.kind,
                "slug": r.slug,
                "status": r.status,
                "version": r.base_version,
                "lock": r.lock,
                "state": r.state,
                "title": str(r.title or r.slug)[:250],
                "applied_at": r.applied_at,
                "conflict": r.state != "applied"
                and (
                    (r.base_version, r.slug, r.kind, r.status)
                    != (r.live_version, r.live_slug, r.live_kind, r.live_status)
                    or r.pending
                    or r.publish_at is not None
                    or r.unpublish_at is not None
                ),
            }
            for r in rows
        ],
    }


async def _entry(session: AsyncSession, box_id: str, entry_id: str, lock: int | None = None):
    query = select(SandboxEntry).where(
        SandboxEntry.id == entry_id,
        SandboxEntry.sandbox_id == box_id,
    )
    if lock is not None:
        query = query.with_for_update()
    row = await session.scalar(query)
    if row is None:
        raise HTTPException(404, "not_found")
    if lock is not None and (row.lock != lock or row.state == "applied"):
        raise HTTPException(409, "copy_conflict")
    return row


async def _original(session: AsyncSession, row: SandboxEntry) -> Content:
    # Match the stable id as well as the revision. Reusing a slug never retargets a copy.
    original = await session.scalar(
        select(Content).where(Content.id == row.content_id).with_for_update()
    )
    if (
        not original
        or original.version != row.base_version
        or original.slug != row.slug
        or original.status != row.status
        or original.content_type_id != row.kind
        or original.publish_at is not None
        or original.unpublish_at is not None
        or next(version_differences(row.original, original.fields, []), None) is not None
        or await session.scalar(
            select(EditorialRevision.id)
            .where(
                EditorialRevision.content_id == row.content_id,
                EditorialRevision.state.not_in(CLOSED),
            )
            .limit(1)
        )
    ):
        raise HTTPException(409, "source_conflict")
    return original


async def _check_fields(session: AsyncSession, kind: str, fields: dict) -> dict:
    if _size(fields) > MAX_BYTES:
        raise HTTPException(413, "too_large")
    definition = await content.content_type_definition(session, get_settings(), kind)
    return validate_fields_or_422(definition, fields)


def _detail(row: SandboxEntry) -> dict:
    return {
        "id": row.id,
        "lock": row.lock,
        "state": row.state,
        "fields": row.fields,
        "changes": list(version_differences(row.original, row.fields, [])),
    }


@router.get("/sandbox/{box_id}/entries/{entry_id}")
async def get_entry(box_id: str, entry_id: str, session: Session, user: Editor):
    return _detail(await _entry(session, box_id, entry_id))


@router.put("/sandbox/{box_id}/entries/{entry_id}")
async def save_copy(box_id: str, entry_id: str, body: SaveCopy, session: Session, user: Editor):
    await ensure_content_types_initialized(session, get_settings())
    row = await _entry(session, box_id, entry_id, body.lock)
    # The regular update API merges top-level keys. Keep the preview identical.
    fields = await _check_fields(session, row.kind, {**row.fields, **body.fields})
    row.fields = fields
    row.state = "changed" if next(version_differences(row.original, fields, []), None) else "clean"
    row.edited_by = user.user_id
    row.approved_by = None
    record_audit(session, user, "sandbox.edit", "sandbox", box_id, {"entry": row.id})
    await content.flush_content_change(session)
    return _detail(row)


@router.post("/sandbox/{box_id}/entries/{entry_id}/approve")
async def approve_copy(
    box_id: str, entry_id: str, body: CopyVersion, session: Session, user: Publisher
):
    await ensure_content_types_initialized(session, get_settings())
    row = await _entry(session, box_id, entry_id, body.lock)
    if row.state != "changed":
        raise HTTPException(409, "copy_conflict")
    await _original(session, row)
    fields = await _check_fields(session, row.kind, row.fields)
    if next(version_differences(row.fields, fields, []), None):
        raise HTTPException(409, "schema")
    row.state = "approved"
    row.approved_by = user.user_id
    record_audit(session, user, "sandbox.approve", "sandbox", box_id, {"entry": row.id})
    await content.flush_content_change(session)
    return _detail(row)


@router.post("/sandbox/{box_id}/apply")
async def apply_copies(
    box_id: str,
    body: ApplyCopies,
    request: Request,
    background: BackgroundTasks,
    session: Session,
    user: Publisher,
    token: Token,
):
    await ensure_content_types_initialized(session, get_settings())
    await _workspace(session, box_id, lock=True)
    selected = {item.id: item.lock for item in body.entries}
    if len(selected) != len(body.entries):
        raise HTTPException(422, "invalid_selection")
    rows = list(
        await session.scalars(
            select(SandboxEntry)
            .where(SandboxEntry.sandbox_id == box_id, SandboxEntry.id.in_(selected))
            .order_by(SandboxEntry.content_id)
            .with_for_update()
        )
    )
    if len(rows) != len(selected) or any(
        row.lock != selected[row.id] or row.state != "approved" or not row.approved_by
        for row in rows
    ):
        raise HTTPException(409, "copy_conflict")

    # Preflight the complete set before invoking any hooks. The first conditional
    # flush also acquires the SQLite writer lock. A failure rolls the batch back.
    for row in rows:
        row.state = "applied"
        row.applied_by = user.user_id
        row.applied_at = utc_now()
    await content.flush_content_change(session)
    originals = [(row, await _original(session, row)) for row in rows]
    for row, original in originals:
        meta = deepcopy(original.meta)
        saved = await content.update_content(
            row.kind,
            row.slug,
            ContentUpdate(fields=deepcopy(row.fields), expected_version=row.base_version),
            background,
            request,
            session,
            get_settings(),
            user,
            token,
        )
        if saved.id != row.content_id or saved.status != row.status:
            raise HTTPException(409, "source_conflict")
        # Plugin transformations or new schema defaults must not introduce changes
        # that the publisher never approved.
        if next(version_differences(saved.fields, row.fields, []), None) or next(
            version_differences(saved.meta, meta, []), None
        ):
            raise HTTPException(409, "modified")
    record_audit(
        session,
        user,
        "sandbox.apply",
        "sandbox",
        box_id,
        {"entries": list(selected)},
        ip=request_ip(request),
    )
    return {"applied": len(rows)}
