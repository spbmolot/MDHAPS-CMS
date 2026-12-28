"""Private editorial snapshots with optimistic workflow transitions."""
from copy import deepcopy
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from app.api.content import (
    content_type_definition,
    create_content_preview_token,
    plugins_before_save,
    snapshot_version,
    version_conflict,
)
from app.api.i18n import emit_translation_changed
from app.config import get_settings
from app.core.datetimes import normalize_datetime_to_utc, utc_now
from app.core.logging import get_logger
from app.core.webhooks import WebhookEvent
from app.db.core_models import Content, Role, User
from app.db.models.content_version import ContentVersion
from app.db.models.editorial import EditorialRevision as Revision
from app.db.models.translation import ContentTranslation, Locale
from app.db.session import get_session, get_session_context
from app.security.auth import TokenData, require_human_user
from app.security.permissions import role_permissions
from app.services.audit import record_audit
from app.services.events import emit_content_event
from app.services.plugins import Caller
from app.services.publication import validate_fields_or_422
from app.services.scheduling import Effects, process_candidates, scheduled_effects
from app.services.themes import check_page_release
from app.services.translation_state import (
    retained_numbers,
    shared_names,
    translation_fields,
    translation_progress,
)

router = APIRouter()
logger = get_logger(__name__)
CLOSED = {"published", "discarded", "superseded"}


class Change(BaseModel):
    action: Literal[
        "save",
        "assign",
        "submit",
        "approve",
        "request_changes",
        "reopen",
        "schedule",
        "reschedule",
        "cancel",
        "publish",
        "discard",
        "restore",
        "undo",
    ]
    base_version: int = Field(ge=1)
    expected_id: str | None
    expected_lock: int | None
    fields: dict | None = None
    meta: dict | None = None
    locale: str | None = None
    translation_id: str | None = None
    translation_version: int | None = None
    confirm_numbers: bool = Field(False, strict=True)
    assignee: str | None = None
    note: str | None = Field(None, max_length=2000)
    publish_at: datetime | None = None
    revision: str | None = None


def require(allowed):
    if not allowed:
        raise HTTPException(403, "Editorial action not permitted")


def ensure(condition, message="Revision changed. Reload before continuing."):
    if not condition:
        raise HTTPException(409, message)


def can_edit(user, content):
    return user.can("content:write") or (
        user.can("content:write:own") and content.created_by == user.user_id
    )


def can_open(user, content):
    return can_edit(user, content) or user.can("translations:write") or user.can("content:preview")


def summary(row):
    summary_data = {
        key: getattr(row, key)
        for key in (
            "id",
            "number",
            "lock",
            "base_version",
            "state",
            "author",
            "assignee",
            "note",
            "reviewer",
            "published_version",
        )
    }
    # SQLite returns naive UTC. Always include a zone for the calendar and workspace.
    summary_data["publish_at"] = normalize_datetime_to_utc(row.publish_at)
    summary_data["created_at"] = normalize_datetime_to_utc(row.created_at)
    return summary_data


async def entry(session, kind, slug, user):
    content = await session.scalar(
        select(Content).where(Content.content_type_id == kind, Content.slug == slug)
    )
    if not content:
        raise HTTPException(404, "Content not found")
    require(can_open(user, content))
    return content


async def head(session, content):
    return await session.scalar(
        select(Revision)
        .where(Revision.content_id == content.id)
        .order_by(Revision.number.desc())
        .limit(1)
    )


async def selected(session, content, revision_id):
    row = await session.get(Revision, revision_id) if revision_id else None
    if not row or row.content_id != content.id:
        raise HTTPException(404, "Revision not found")
    return row


async def people(session):
    users = await session.execute(
        select(User.id, User.username, Role.name, Role.permissions)
        .join(Role, User.role_id == Role.id)
        .where(User.is_active)
        .order_by(User.username)
    )
    return [
        {"id": key, "name": name}
        for key, name, role, grants in users
        if "content:publish" in role_permissions(role, grants)
    ]


@router.get("")
async def inbox(
    session: AsyncSession = Depends(get_session), user: TokenData = Depends(require_human_user)
):
    require(user.can("content:read"))
    query = (
        select(Revision, Content)
        .join(Content, Content.id == Revision.content_id)
        .where(Revision.state.not_in(CLOSED))
        .order_by(Revision.created_at.desc())
    )
    if not user.can("content:publish"):
        query = query.where((Revision.author == user.user_id) | (Revision.assignee == user.user_id))
    return [
        {
            **summary(row),
            "type": c.content_type_id,
            "slug": c.slug,
            "title": row.data["fields"].get("title") or c.slug,
        }
        for row, c in await session.execute(query.limit(150))
        if can_open(user, c)
    ]


@router.get("/{kind}/{slug}")
async def workspace(
    kind: str,
    slug: str,
    revision: str | None = None,
    session: AsyncSession = Depends(get_session),
    user: TokenData = Depends(require_human_user),
):
    c = await entry(session, kind, slug, user)
    latest = await head(session, c)
    active = latest if latest and latest.state not in CLOSED else None
    row = await selected(session, c, revision) if revision else active
    locales = (
        await session.scalars(select(Locale).where(Locale.is_active, ~Locale.is_default))
    ).all()
    translations = {
        t.locale_id: t
        for t in await session.scalars(
            select(ContentTranslation).where(ContentTranslation.content_id == c.id)
        )
    }
    sources = {
        v.version: v.fields
        for v in await session.scalars(
            select(ContentVersion).where(
                ContentVersion.content_id == c.id,
                ContentVersion.version.in_(
                    {t.source_version for t in translations.values() if t.source_version}
                ),
            )
        )
    }
    languages = {}
    for loc in locales:
        t = translations.get(loc.id)
        languages[loc.code] = {
            "name": loc.native_name,
            "id": t.id if t else None,
            "version": t.version if t else None,
            "fields": t.fields if t else {},
            "source": sources.get(t.source_version) if t else None,
            "source_version": t.source_version if t else None,
        }
    history = (
        await session.execute(
            select(Revision.id, Revision.number, Revision.state, Revision.created_at)
            .where(Revision.content_id == c.id)
            .order_by(Revision.number.desc())
            .limit(60)
        )
    ).mappings()
    return {
        "content_id": c.id,
        "base_version": c.version,
        "live": {"fields": c.fields, "meta": c.meta or {}},
        "can_edit": can_edit(user, c),
        "languages": languages,
        "people": await people(session),
        "latest": summary(latest) if latest else None,
        "revision": {**summary(row), **row.data} if row else None,
        "history": [
            {**item, "created_at": normalize_datetime_to_utc(item["created_at"])}
            for item in history
        ],
    }


@router.post("/{kind}/{slug}/{revision}/preview")
async def preview(
    kind: str,
    slug: str,
    revision: str,
    session: AsyncSession = Depends(get_session),
    user: TokenData = Depends(require_human_user),
):
    c = await entry(session, kind, slug, user)
    require(user.can("content:preview"))
    row = await selected(session, c, revision)
    token, expires = create_content_preview_token(kind, slug, get_settings(), revision=row.id)
    return {"preview_token": token, "expires_at": expires}


async def language(session, c, code):
    loc = await session.scalar(
        select(Locale).where(Locale.code == code, Locale.is_active, ~Locale.is_default)
    )
    if not loc:
        raise HTTPException(422, "Unknown or inactive translation locale")
    t = await session.scalar(
        select(ContentTranslation).where(
            ContentTranslation.content_id == c.id, ContentTranslation.locale_id == loc.id
        )
    )
    return loc, t


def identity(t):
    return (t.id, t.version) if t else (None, None)


async def save(session, c, last, user, change):
    current = last if last and last.state not in CLOSED else None
    if current:
        ensure(current.state in ("editing", "changes"))
        ensure(current.base_version == c.version)
    number = last.number + 1 if last else 1
    base = {"fields": c.fields, "meta": c.meta or {}}
    data = (
        deepcopy(current.data)
        if current
        else {**base, "base": base, "translations": {}, "source_revision": number}
    )
    if change.action in ("restore", "undo"):
        require(can_edit(user, c))
        old = await selected(session, c, change.revision)
        if old.data["translations"] or data["translations"]:
            require(user.can("translations:write"))
        undo = change.action == "undo"
        if undo:
            ensure(old.published_version == c.version and not current)
        value = old.data["base"] if undo else old.data
        data.update(
            fields=value["fields"], meta=value["meta"], source_revision=number, translations={}
        )
        for code, prev in old.data["translations"].items():
            loc, t = await language(session, c, code)
            ensure(loc.id == prev["locale_id"])
            if undo:
                ensure(
                    t is not None
                    and t.source_version == c.version
                    and t.version == (prev["version"] or 0) + 1
                )
            elif old.published_version is None:
                ensure(identity(t) == (prev["id"], prev["version"]))
            target = prev["before"] if undo else prev
            data["translations"][code] = translation_snapshot(
                t, loc, target["fields"], data, user, status=target["status"], meta=target["meta"]
            )
            if not undo and prev["source"] != value["fields"]:
                data["translations"][code].update(
                    source=prev["source"], source_revision=prev["source_revision"]
                )
    elif change.locale:
        require(user.can("translations:write"))
        loc, t = await language(session, c, change.locale)
        prev = data["translations"].get(change.locale)
        ensure(identity(t) == (change.translation_id, change.translation_version))
        if prev:
            ensure((prev["id"], prev["version"], prev["locale_id"]) == (*identity(t), loc.id))
        if change.fields is None:
            raise HTTPException(422, "Translation fields required")
        definition = await content_type_definition(session, get_settings(), c.content_type_id)
        fields = validate_fields_or_422(definition, change.fields, translation=True)
        data["translations"][change.locale] = translation_snapshot(
            t, loc, fields, data, user, meta=t.meta if t else None
        )
    else:
        require(can_edit(user, c))
        if change.fields is None:
            raise HTTPException(422, "Fields required")
        if data["fields"] != change.fields:
            data["source_revision"] = number
        data.update(
            fields=change.fields, meta=change.meta if change.meta is not None else data["meta"]
        )
    row = Revision(
        content_id=c.id,
        number=number,
        base_version=c.version,
        author=user.user_id,
        data=data,
        assignee=current.assignee if current else None,
        note=current.note if current else None,
    )
    if current:
        current.state = "superseded"
    session.add(row)
    return row


def translation_snapshot(t, loc, fields, data, user, *, status="published", meta=None):
    key, version = identity(t)
    return {
        "id": key,
        "version": version,
        "locale_id": loc.id,
        "fields": fields,
        "meta": meta,
        "status": status,
        "author": user.user_id,
        "source": data["fields"],
        "source_revision": data["source_revision"],
        "before": {
            "fields": t.fields if t else fields,
            "meta": t.meta if t else None,
            "status": t.status if t else "draft",
        },
    }


async def validate(session, c, row, *, check_numbers=False):
    ensure(c.version == row.base_version)
    definition = await content_type_definition(session, get_settings(), c.content_type_id)
    validate_fields_or_422(definition, row.data["fields"])
    for code, part in row.data["translations"].items():
        ensure(
            translation_fields(part["source"], shared_names(definition["fields"]))
            == translation_fields(row.data["fields"], shared_names(definition["fields"])),
            "Review translation against the new source: " + code,
        )
        loc, t = await language(session, c, code)
        ensure(
            loc.id == part["locale_id"] and identity(t) == (part["id"], part["version"]),
            "Translation changed: " + code,
        )
        translated = validate_fields_or_422(definition, part["fields"], translation=True)
        if check_numbers:
            original = c.fields
            if t and t.source_version and t.source_version != c.version:
                original = await session.scalar(select(ContentVersion.fields).where(
                    ContentVersion.content_id == c.id,
                    ContentVersion.version == t.source_version,
                )) or c.fields
            paths = retained_numbers(
                original, row.data["fields"], translated, shared_names(definition["fields"])
            )
            if paths:
                raise HTTPException(422, detail={
                    "code": "review_numbers", "fields": paths[:20], "locale": code,
                    "message": "Review numbers from the previous source before submitting.",
                })
    await check_page_release(
        session, c.content_type_id, row.data["fields"], c.id, row.data["translations"], slug=c.slug
    )
    return definition


def release_rights(user, row):
    require(user.can("content:publish"))
    if row.data["translations"]:
        require(user.can("translations:publish"))


async def publish(session, background, c, row, actor, *, scheduled=False):
    release_rights(actor, row)
    definition = await validate(session, c, row)
    fields, meta = await plugins_before_save(
        session,
        Caller(actor),
        content_type=c.content_type_id,
        slug=c.slug,
        status_="published",
        fields=deepcopy(row.data["fields"]),
        meta=deepcopy(row.data["meta"]),
        previous=c,
    )
    ensure(
        fields == row.data["fields"] or not row.data["translations"],
        "Plugin modified translated source",
    )
    previous = c.status
    c.fields = validate_fields_or_422(definition, fields)
    c.meta = meta
    await check_page_release(
        session, c.content_type_id, c.fields, c.id, row.data["translations"], slug=c.slug
    )
    c.status = "published"
    c.published_at = utc_now()
    c.publish_at = None
    c.version += 1
    c.updated_by = actor.user_id
    row.state = "published"
    row.publish_at = None
    row.published_version = c.version
    await session.flush()
    await session.refresh(c)
    snapshot_version(
        session,
        c,
        change_type="publish",
        user_id=actor.user_id,
        summary=f"Editorial revision {row.number}",
    )
    for code, part in row.data["translations"].items():
        loc, t = await language(session, c, code)
        ensure(loc.id == part["locale_id"] and identity(t) == (part["id"], part["version"]))
        event = WebhookEvent.TRANSLATION_UPDATED if t else WebhookEvent.TRANSLATION_CREATED
        old = t.status if t else None
        if not t:
            t = ContentTranslation(content_id=c.id, locale_id=loc.id, version=1)
            session.add(t)
        else:
            t.version += 1
        t.fields = validate_fields_or_422(definition, part["fields"], translation=True)
        t.meta = part["meta"]
        t.translated_by = part["author"]
        t.status = part["status"]
        t.source_version = c.version
        t.progress = translation_progress(
            definition, c.fields, t.fields, published=t.status == "published"
        )
        await session.flush()
        await emit_translation_changed(
            session, background, c, t, code, event, old, notify_parent=False
        )
    await emit_content_event(
        session,
        background,
        WebhookEvent.CONTENT_UPDATED,
        c,
        previous_status=previous,
        # Scheduled releases use the durable search and theme workers directly.
        dispatch_sync=not scheduled,
    )
    record_audit(
        session,
        actor,
        "editorial.publish",
        "content",
        c.id,
        {"revision": row.number, "version": c.version},
    )


async def transition(session, c, row, user, change, background):
    action = change.action
    editor = user.can("content:publish")
    contributor = can_edit(user, c) or (
        user.can("translations:write") and row.author == user.user_id
    )
    ensure(row.state not in CLOSED)
    if action != "discard" and action != "cancel":
        ensure(row.base_version == c.version)
    if action == "assign":
        require(contributor)
        ensure(row.state in ("editing", "changes", "review"))
        if change.assignee:
            ensure(
                any(p["id"] == change.assignee for p in await people(session)),
                "Reviewer unavailable",
            )
        row.assignee = change.assignee
    elif action == "submit":
        require(contributor)
        ensure(row.state in ("editing", "changes"))
        await validate(session, c, row, check_numbers=not change.confirm_numbers)
        row.state = "review"
    elif action in ("approve", "request_changes"):
        require(editor and (not row.assignee or user.user_id == row.assignee))
        ensure(row.state == "review")
        if action == "approve":
            await validate(session, c, row)
        row.state = "approved" if action == "approve" else "changes"
        row.note = change.note
        row.reviewer = user.user_id
    elif action == "reopen":
        require(editor or (row.state == "review" and contributor))
        ensure(row.state in ("review", "approved"))
        row.state = "editing"
    elif action == "discard":
        require(editor or (can_edit(user, c) and row.state in ("editing", "changes")))
        ensure(row.state != "scheduled")
        row.state = "discarded"
    elif action == "cancel":
        require(editor)
        ensure(row.state == "scheduled")
        row.publish_at = None
        row.scheduled_by = None
        row.state = "approved"
    elif action in ("schedule", "reschedule"):
        release_rights(user, row)
        ensure(row.state == ("approved" if action == "schedule" else "scheduled"))
        when = normalize_datetime_to_utc(change.publish_at)
        if not when or when <= utc_now() or not change.publish_at.tzinfo:
            raise HTTPException(422, "Choose a future publication time with timezone")
        ensure(
            not c.publish_at
            and (not c.unpublish_at or when < normalize_datetime_to_utc(c.unpublish_at)),
            "Conflicting publication window",
        )
        await validate(session, c, row)
        row.publish_at = when
        row.state = "scheduled"
        row.scheduled_by = user.user_id
    elif action == "publish":
        ensure(row.state == "approved")
        await publish(session, background, c, row, user)


@router.post("/{kind}/{slug}")
async def change_revision(
    kind: str,
    slug: str,
    change: Change,
    background: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    user: TokenData = Depends(require_human_user),
):
    c = await entry(session, kind, slug, user)
    row = await head(session, c)
    if (
        change.action == "publish"
        and row
        and row.id == change.expected_id
        and row.state == "published"
    ):
        release_rights(user, row)
        return summary(row)
    ensure(change.base_version == c.version)
    ensure(
        (change.expected_id, change.expected_lock) == ((row.id, row.lock) if row else (None, None))
    )
    try:
        if change.action in ("save", "restore", "undo"):
            row = await save(session, c, row, user, change)
        else:
            ensure(row is not None)
            await transition(session, c, row, user, change, background)
        await session.flush()
    except (StaleDataError, IntegrityError) as exc:
        raise version_conflict() from exc
    if change.action not in ("save", "publish"):
        record_audit(
            session,
            user,
            "editorial." + change.action,
            "content",
            c.id,
            {"revision": row.number, "assignee": row.assignee, "state": row.state},
        )
    return summary(row)


async def run_due(now: datetime | None = None, *, effects: Effects | None = None) -> int:
    fixed_time = normalize_datetime_to_utc(now)
    cutoff = fixed_time or utc_now()
    query = select(Revision.id, Revision.content_id, Revision.lock, Revision.publish_at).where(
        Revision.state == "scheduled", Revision.publish_at <= cutoff
    )

    async def apply(candidate):
        pending = (
            select(Revision)
            .where(
                Revision.id == candidate.id,
                Revision.lock == candidate.lock,
                Revision.state == "scheduled",
                Revision.publish_at <= cutoff,
            )
            .with_for_update(skip_locked=True)
        )
        background = BackgroundTasks()
        try:
            async with get_session_context() as session:
                # Window expiry locks content first, then its scheduled revision.
                # Keep that order here as well. SQLite also checks both versions
                # when flushing, since it does not implement SELECT FOR UPDATE.
                c = await session.get(
                    Content, candidate.content_id, with_for_update={"skip_locked": True}
                )
                if not c:
                    return None
                end = normalize_datetime_to_utc(c.unpublish_at)
                if end is not None and end <= (fixed_time or utc_now()):
                    # The scheduler closes expired windows in one transaction.
                    # Never publish if expiry was delayed or raced this tick.
                    return None
                row = await session.scalar(pending)
                if not row:
                    return None
                grants = await session.execute(
                    select(User.id, User.email, Role.name, Role.permissions)
                    .join(Role, Role.id == User.role_id)
                    .where(User.id == row.scheduled_by, User.is_active)
                )
                person = grants.one_or_none()
                require(person is not None)
                actor = TokenData(
                    user_id=person.id,
                    email=person.email,
                    role=person.name,
                    exp=cutoff,
                    permissions=role_permissions(person.name, person.permissions),
                )
                await publish(session, background, c, row, actor, scheduled=True)
                if end is not None and end <= (fixed_time or utc_now()):
                    # Validation or a plugin ran past the deadline. Discard the
                    # uncommitted release, outbox and in-memory callbacks.
                    return None
                await session.commit()
            return background
        except HTTPException as exc:
            # A revoked grant, a newer live version or a schema change needs
            # human intervention. Outages retry on the next scheduler tick.
            logger.warning(
                "Editorial publication deferred", revision=candidate.id, status=exc.status_code
            )
            if 400 <= exc.status_code < 500:
                async with get_session_context() as session:
                    row = await session.scalar(pending)
                    if row:
                        row.state = "changes"
                        row.publish_at = None
                        row.scheduled_by = None
                        row.note = f"Publication blocked (HTTP {exc.status_code})"
                        record_audit(
                            session,
                            None,
                            "editorial.blocked",
                            "content",
                            row.content_id,
                            {"revision": row.number},
                        )
                        await session.commit()

    async with scheduled_effects(effects) as queue:
        return await process_candidates(query, (Revision.publish_at, Revision.id), apply, queue)
