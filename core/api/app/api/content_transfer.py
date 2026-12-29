"""Import drafts from CMS exports and review isolated content changes."""

import json
from copy import deepcopy
from typing import Annotated, Any, Literal, cast

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import delete, func, select, true
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import ColumnElement
from starlette.concurrency import run_in_threadpool

from app.api import content
from app.api.editorial import CLOSED
from app.config import get_settings
from app.core.datetimes import utc_now
from app.db.core_models import Content, Media
from app.db.models.content_transfer import ContentSandbox, ImportedSource, SandboxEntry
from app.db.models.editorial import EditorialRevision
from app.db.models.media_library import MediaFingerprint
from app.db.session import get_session
from app.security.auth import TokenData, bearer_token, require_human_user, require_permission
from app.services import cms_sources
from app.services import transfer_images as images
from app.services import transfer_stage as staging
from app.services.audit import record_audit, request_ip
from app.services.cms_migration import LIMIT, MAX_IMAGES, MAX_RECORDS, prepare_migration
from app.services.content_import import MAX_BYTES, MAX_ROWS, parse_export
from app.services.content_types import ensure_content_types_initialized, validate_content_fields
from app.services.editor_search import title_match
from app.services.editorial_policy import require_review
from app.services.publication import ContentCreate, ContentUpdate, prepare_fields_for_write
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
    index: int = Field(ge=0, lt=MAX_RECORDS, strict=True)
    slug: str = Field(min_length=1, max_length=255)


SourceFormat = Literal[
    "wxr", "csv", "json", "auto", "ghost", "drupal", "joomla", "wp_rest", "jsonfeed", "rss", "atom"
]


class ImportFile(StrictInput):
    rights: bool = Field(False, strict=True)
    confirm: bool = Field(False, strict=True)
    stage: str | None = Field(None, pattern=r"^[a-f0-9]{32}$")
    include_media: list[str] | None = Field(None, max_length=images.MAX_COUNT)
    data: str = ""
    format: SourceFormat = "auto"
    migration: bool = Field(False, strict=True)
    selection: list[Pick] = Field(default_factory=list, max_length=MAX_RECORDS)
    plan: list[Pick] = Field(default_factory=list, max_length=MAX_RECORDS)
    media: dict[str, str] = Field(default_factory=dict, max_length=MAX_IMAGES)


class MediaLookup(StrictInput):
    digests: list[Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]] = Field(max_length=MAX_IMAGES)


@router.post("/transfer/media-lookup")
async def migration_media_lookup(
    body: MediaLookup, session: Session, user: Editor
) -> dict[str, Any]:
    """Reuse byte-identical local originals, with the same access as the media browser."""
    if not user.can("media:write:own"):
        raise HTTPException(403, "forbidden")
    query = (
        select(MediaFingerprint.digest, Media.url)
        .join(Media, Media.id == MediaFingerprint.media_id)
        .where(
            MediaFingerprint.digest.in_(body.digests),
            Media.mime_type.in_(("image/jpeg", "image/png", "image/webp", "image/gif")),
            Media.url.startswith("/uploads/"),
        )
        .order_by(Media.created_at, Media.id)
    )
    if not user.can("media:read"):
        query = query.where(Media.uploaded_by == user.user_id)
    return {"items": {row.digest: row.url for row in await session.execute(query)}}


async def _export(request: Request, *, apply: bool = False) -> ImportFile:
    # The JSON envelope can include escaped quotes and newlines in a UTF-8 file.
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 2 * LIMIT + 3 * 1024 * 1024:
            raise HTTPException(413, "too_large")
        body.extend(chunk)
    try:
        source = await run_in_threadpool(ImportFile.model_validate_json, body)
        if not source.rights:
            raise HTTPException(422, "rights_required")
        if apply and not source.confirm:
            raise HTTPException(422, "confirmation_required")
        if source.stage and not source.migration:
            raise HTTPException(422, "invalid_stage")
        if not source.migration:
            if len(source.data.encode()) > MAX_BYTES:
                raise HTTPException(413, "too_large")
            if source.media or source.plan or len(source.selection) > MAX_ROWS:
                raise HTTPException(422, "invalid_selection")
            if source.format == "auto":
                source.format = cast(
                    SourceFormat, await run_in_threadpool(cms_sources.detect, source.data)
                )
            source.migration = source.format not in ("csv", "json", "wxr")
        return source
    except (ValueError, RecursionError) as exc:
        raise HTTPException(422, "invalid_export") from exc


async def _resolve(source: ImportFile, user: TokenData) -> staging.State:
    state: staging.State = {}
    if source.stage:
        state = await staging.read(user.user_id, source.stage)
        staging.require_owner_permissions(user, state)
        if state["state"] != "ready":
            raise HTTPException(409, "invalid_stage")
        if state.get("site"):
            if source.model_fields_set.intersection({"data", "media", "format"}):
                raise HTTPException(422, "invalid_stage")
            source.data = await staging.private(user.user_id, source.stage, "export")
            source.format = state["format"]
            links = state["links"]
            selected = set(links if source.include_media is None else source.include_media)
            if not selected.issubset(links):
                raise HTTPException(422, "invalid_media")
            source.media = {src: target for src, target in links.items() if src in selected}
        elif not source.data or not user.can("media:write:own"):
            raise HTTPException(422, "invalid_stage")
    if source.include_media is not None and not state.get("site"):
        raise HTTPException(422, "invalid_media")
    if source.media:
        if set(source.media.values()).intersection(images.allowed(state)) and not user.can(
            "media:write:own"
        ):
            raise HTTPException(403, "forbidden")
        if set(source.media.values()) - images.allowed(state) and not user.can("media:read"):
            raise HTTPException(403, "forbidden")
    return state


async def _prepare(session: AsyncSession, source: ImportFile) -> tuple[str, list[dict[str, Any]]]:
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
async def preview_transfer(
    request: Request, response: Response, session: Session, user: Editor
) -> dict[str, Any]:
    response.headers["Cache-Control"] = "private, no-store"
    source = await _export(request)
    state = await _resolve(source, user)
    if source.migration:
        kind, theme, converted = await prepare_migration(
            session,
            source.data,
            source.format,
            source.plan,
            source.media,
            private_urls=images.allowed(state),
            limit=state.get("limit", MAX_RECORDS),
        )
        return {
            "format": kind,
            "theme": theme,
            "items": [c.row for c in converted],
            "media": source.media,
            **({"wp_counts": state["wp_counts"]} if "wp_counts" in state else {}),
        }
    kind, items = await _prepare(session, source)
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
) -> dict[str, Any]:
    source = await _export(request, apply=True)
    if not source.selection or len({row.index for row in source.selection}) != len(
        source.selection
    ):
        raise HTTPException(422, "invalid_selection")
    state = await _resolve(source, user)
    if source.migration:
        return await _apply_migration(source, request, background, session, user, token, state)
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
            drafts[key] = ContentCreate.model_validate({"slug": row.slug, "fields": item["fields"]})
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
        {"format": kind, "count": len(imported), "rights": True, "confirmed": True},
        ip=request_ip(request),
    )
    return {"items": imported}


async def _apply_migration(
    source: ImportFile,
    request: Request,
    background: BackgroundTasks,
    session: AsyncSession,
    user: TokenData,
    token: str | None,
    state: staging.State,
) -> dict[str, Any]:
    kind, theme, candidates = await prepare_migration(
        session,
        source.data,
        source.format,
        source.plan or source.selection,
        source.media,
        source.selection,
        private_urls=images.allowed(state),
        limit=state.get("limit", MAX_RECORDS),
    )
    created = []
    try:
        selected = [candidates[pick.index].row for pick in source.selection]
        replaced, pending = await images.promote(session, user, state, selected, background)
        promoted = {
            key: replaced[value]
            for key, value in source.media.items()
            if value in replaced and any(key in row.get("media", []) for row in selected)
        }
        # A deleted destination releases its receipt, even on older SQLite databases
        # where foreign-key cascades were disabled. A live receipt is never replaced.
        await session.execute(
            delete(ImportedSource)
            .where(
                ImportedSource.source_key.in_(
                    [key for r in source.selection for key in candidates[r.index].keys]
                ),
                ~select(Content.id).where(Content.id == ImportedSource.content_id).exists(),
            )
            .execution_options(synchronize_session=False)
        )
        for pick in source.selection:
            candidate = candidates[pick.index]
            row = candidate.row
            saved = await content.create_content(
                row["type"],
                ContentCreate.model_validate({"slug": pick.slug, "fields": row["fields"]}),
                background,
                request,
                session,
                get_settings(),
                user,
                token,
            )
            session.add_all(
                ImportedSource(
                    source_key=key, fingerprint=candidate.fingerprint, content_id=saved.id
                )
                for key in candidate.keys
            )
            await session.flush()
            created.append(
                {
                    key: row[key]
                    for key in ("type", "index", "slug", "source_url", "target_url", "warnings")
                    if key in row
                }
                | {"id": saved.id}
            )
    except IntegrityError as exc:
        raise HTTPException(409, "duplicate") from exc
    record_audit(
        session,
        user,
        "transfer.import",
        "content",
        None,
        {
            "format": kind,
            "count": len(created),
            "migration": True,
            "rights": True,
            "confirmed": True,
            "stage": source.stage,
            "images": len(replaced),
        },
        ip=request_ip(request),
    )
    if source.stage:
        # Reject cancellation/replacement during preflight or plugin processing.
        current = await staging.read(user.user_id, source.stage)
        if current["revision"] != state["revision"]:
            raise HTTPException(409, "invalid_stage")
        await images.commit(session, pending)
    return {"format": kind, "theme": theme, "items": created, "media": promoted}


class CreateSandbox(StrictInput):
    name: str = Field(min_length=1, max_length=100)
    q: str | None = Field(default=None, max_length=200)
    expected_count: int | None = Field(default=None, ge=1, le=1000, strict=True)


class CopyVersion(StrictInput):
    lock: Lock


class SaveCopy(CopyVersion):
    fields: dict[str, Any]


class Selected(CopyVersion):
    id: str = Field(min_length=1, max_length=64)


class ApplyCopies(StrictInput):
    entries: list[Selected] = Field(min_length=1, max_length=100)


def _box(box: ContentSandbox) -> dict[str, Any]:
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


def _size(fields: dict[str, Any]) -> int:
    try:
        raw = json.dumps(fields, ensure_ascii=False, allow_nan=False)
        if "\\u0000" in raw:
            raise ValueError
        return len(raw.encode())
    except (ValueError, RecursionError) as exc:
        raise HTTPException(422, "invalid") from exc


@router.get("/sandbox")
async def list_sandboxes(session: Session, user: Editor) -> dict[str, Any]:
    result = await session.scalars(
        select(ContentSandbox).order_by(ContentSandbox.created_at.desc(), ContentSandbox.id)
    )
    return {"items": [_box(box) for box in result]}


async def _source_filter(session: AsyncSession, q: str | None) -> ColumnElement[bool]:
    if q is None:
        return true()
    if not q.strip():
        raise HTTPException(422, "empty_selection")
    return cast(
        ColumnElement[bool],
        await title_match(session, q.strip(), Content.fields["title"].as_string(), Content.slug),
    )


@router.get("/sandbox/count")
async def count_sources(
    session: Session, user: Editor, q: str | None = Query(None, max_length=200)
) -> dict[str, Any]:
    query = select(func.count()).select_from(Content).where(await _source_filter(session, q))
    return {"count": await session.scalar(query)}


@router.post("/sandbox", status_code=201)
async def create_sandbox(body: CreateSandbox, session: Session, user: Editor) -> dict[str, Any]:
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
async def remove_sandbox(box_id: str, session: Session, user: Editor) -> Response:
    box = await _workspace(session, box_id, lock=True)
    if box.created_by != user.user_id and not user.can("content:publish"):
        raise HTTPException(403, "forbidden")
    await session.execute(delete(SandboxEntry).where(SandboxEntry.sandbox_id == box.id))
    await session.delete(box)
    record_audit(session, user, "sandbox.remove", "sandbox", box.id)
    return Response(status_code=204)


def _active_revision() -> ColumnElement[bool]:
    return (
        select(EditorialRevision.id)
        .where(EditorialRevision.content_id == Content.id, EditorialRevision.state.not_in(CLOSED))
        .correlate(Content)
        .exists()
    )


@router.get("/sandbox/{box_id}")
async def sandbox_entries(box_id: str, session: Session, user: Editor) -> dict[str, Any]:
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


async def _entry(
    session: AsyncSession, box_id: str, entry_id: str, lock: int | None = None
) -> SandboxEntry:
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


async def _check_fields(
    session: AsyncSession, kind: str, fields: dict[str, Any], previous: dict[str, Any]
) -> dict[str, Any]:
    if _size(fields) > MAX_BYTES:
        raise HTTPException(413, "too_large")
    definition = await content.content_type_definition(session, get_settings(), kind)
    return prepare_fields_for_write(definition, fields, previous=previous)


def _detail(row: SandboxEntry) -> dict[str, Any]:
    return {
        "id": row.id,
        "lock": row.lock,
        "state": row.state,
        "fields": row.fields,
        "changes": list(version_differences(row.original, row.fields, [])),
    }


@router.get("/sandbox/{box_id}/entries/{entry_id}")
async def get_entry(box_id: str, entry_id: str, session: Session, user: Editor) -> dict[str, Any]:
    return _detail(await _entry(session, box_id, entry_id))


@router.put("/sandbox/{box_id}/entries/{entry_id}")
async def save_copy(
    box_id: str, entry_id: str, body: SaveCopy, session: Session, user: Editor
) -> dict[str, Any]:
    await ensure_content_types_initialized(session, get_settings())
    row = await _entry(session, box_id, entry_id, body.lock)
    # The regular update API merges top-level keys. Keep the preview identical.
    fields = await _check_fields(session, row.kind, {**row.fields, **body.fields}, row.fields)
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
) -> dict[str, Any]:
    await ensure_content_types_initialized(session, get_settings())
    row = await _entry(session, box_id, entry_id, body.lock)
    if row.state != "changed":
        raise HTTPException(409, "copy_conflict")
    if await require_review(session) and row.edited_by == user.user_id:
        raise HTTPException(403, "Independent review required")
    await _original(session, row)
    fields = await _check_fields(session, row.kind, row.fields, row.fields)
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
) -> dict[str, Any]:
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
            ContentUpdate.model_validate(
                {"fields": deepcopy(row.fields), "expected_version": row.base_version}
            ),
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
