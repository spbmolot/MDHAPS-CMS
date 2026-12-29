"""Private editorial snapshots with optimistic workflow transitions."""
from copy import deepcopy
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer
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
from app.db.models.editorial import EditorialPolicy
from app.db.models.editorial import EditorialRevision as Revision
from app.db.models.translation import ContentTranslation, Locale
from app.db.session import get_session, get_session_context
from app.security.auth import TokenData, require_human_user
from app.security.permissions import role_permissions
from app.services.audit import record_audit
from app.services.editorial_numbers import submission_evidence, verify_numbers
from app.services.editorial_policy import require_review
from app.services.events import emit_content_event
from app.services.plugins import Caller
from app.services.publication import (
    identify_fields_or_422,
    prepare_fields_for_write,
    validate_fields_or_422,
)
from app.services.scheduling import Effects, process_candidates, scheduled_effects
from app.services.themes import check_page_release
from app.services.translation_state import (
    retained_number_checks,
    same_translation_fields,
    shared_names,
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
    number_confirmations: list[Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]] = Field(
        default_factory=list
    )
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


async def contributors(session, content, row):
    # All editors within the open revision chain, not just the last to save.
    users = {row.author, *row.data.get("contributors", ())}
    users.update(part["author"] for part in row.data["translations"].values())
    if "contributors" not in row.data and row.number > 1:
        # Revisions saved before the policy existed lack a contributor list.
        # Reconstruct only the open chain, stopping at the last closed cycle.
        closed = await session.scalar(
            select(func.max(Revision.number)).where(
                Revision.content_id == content.id,
                Revision.number < row.number,
                Revision.state.in_(("published", "discarded")),
            )
        )
        users.update(
            await session.scalars(
                select(Revision.author).distinct().where(
                    Revision.content_id == content.id,
                    Revision.number > (closed or 0),
                    Revision.number < row.number,
                )
            )
        )
    if content.status != "published":
        users.update((content.created_by, content.updated_by))
    return users


def eligible(grants, translated):
    return (
        "content:publish" in grants
        and "content:read" in grants
        and bool(grants & {"content:preview", "content:write", "translations:write"})
        and (not translated or "translations:publish" in grants)
    )


async def has_independent_review(session, content, row):
    if not row.reviewer or row.reviewer in await contributors(session, content, row):
        return False
    reviewer = (
        await session.execute(
            select(Role.name, Role.permissions)
            .join(User, User.role_id == Role.id)
            .where(User.id == row.reviewer, User.is_active)
        )
    ).one_or_none()
    return bool(
        reviewer
        and eligible(role_permissions(*reviewer), bool(row.data["translations"]))
    )


async def check_review(session, content, row):
    enabled = await require_review(session)
    if enabled:
        ensure(
            await has_independent_review(session, content, row),
            "Reopen the revision for approval by an independent editor.",
        )
    return enabled


async def people(session, *, exclude=None, independent=False, translated=False):
    users = await session.execute(
        select(User.id, User.username, Role.name, Role.permissions)
        .join(Role, User.role_id == Role.id)
        .where(User.is_active)
        .order_by(User.username)
    )
    return [
        {"id": key, "name": name}
        for key, name, role, grants in users
        if (not exclude or key not in exclude)
        and (
            eligible(role_permissions(role, grants), translated)
            if independent else "content:publish" in role_permissions(role, grants)
        )
    ]


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)
    enabled: StrictBool
    version: int = Field(strict=True, ge=1)


@router.get("/policy")
async def read_policy(
    session: AsyncSession = Depends(get_session), user: TokenData = Depends(require_human_user)
) -> Policy:
    require(user.can("content:read") or user.can("settings:manage"))
    row = await session.get(EditorialPolicy, 1)
    return Policy.model_validate(row) if row else Policy(enabled=False, version=1)


@router.put("/policy")
async def change_policy(
    change: Policy,
    session: AsyncSession = Depends(get_session),
    user: TokenData = Depends(require_human_user),
) -> Policy:
    require(user.can("settings:manage"))
    row = await session.get(EditorialPolicy, 1, with_for_update=True)
    ensure(change.version == (row.version if row else 1), "Editorial settings have changed.")
    if not row:
        # Metadata-only databases have no seed migration.
        row = EditorialPolicy(id=1, enabled=False)
        session.add(row)
    try:
        await session.flush()
        if row.enabled != change.enabled:
            row.enabled = change.enabled
            await session.flush()
            record_audit(
                session, user, "editorial.policy", "editorial_policy", "1",
                {"enabled": row.enabled, "version": row.version},
            )
    except (IntegrityError, StaleDataError) as exc:
        raise version_conflict() from exc
    return Policy.model_validate(row)


@router.get("")
async def inbox(
    session: AsyncSession = Depends(get_session),
    user: TokenData = Depends(require_human_user),
    state: Literal["editing", "review", "changes", "approved", "scheduled"] | None = None,
    assigned_to_me: bool = False,
    limit: int = Query(150, ge=1, le=150),
    offset: int = Query(0, ge=0, le=2_147_483_647),
    paged: bool = False,
    cursor: str | None = Query(None, max_length=160),
):
    """Keep the legacy list by default. Paged clients can continue across new submissions."""
    require(user.can("content:read"))
    # Keep the same visibility as can_open, before pagination. Avoid loading snapshots
    # of full pages, translations and the live copy just to show a title.
    query = (
        select(
            Revision,
            Content.content_type_id,
            Content.slug,
            Revision.data[("fields", "title")].label("title"),
        )
        .options(defer(Revision.data))
        .join(Content, Content.id == Revision.content_id)
        .where(Revision.state.not_in(CLOSED))
        .order_by(Revision.created_at.desc(), Revision.id.desc())
    )
    if not user.can("content:publish"):
        query = query.where((Revision.author == user.user_id) | (Revision.assignee == user.user_id))
    if not (user.can("content:write") or user.can("translations:write") or user.can("content:preview")):
        if not user.can("content:write:own"):
            return {"items": [], "next_cursor": None} if paged else []
        query = query.where(Content.created_by == user.user_id)
    if assigned_to_me:
        query = query.where(Revision.assignee == user.user_id)
    if state:
        query = query.where(Revision.state == state)
    if cursor is not None:
        try:
            timestamp, key = cursor.split("/", 1)
            at = datetime.fromisoformat(timestamp)
            if offset or not key or "\x00" in key or at.tzinfo is None:
                raise ValueError
            at = normalize_datetime_to_utc(at)
        except (ValueError, OverflowError) as exc:
            raise HTTPException(422, "Invalid editorial cursor or offset") from exc
        query = query.where(
            (Revision.created_at < at)
            | ((Revision.created_at == at) & (Revision.id < key))
        )
    rows = (await session.execute(query.offset(offset).limit(limit + int(paged)))).all()
    items = [
        {**summary(row), "type": kind, "slug": slug, "title": title or slug}
        for row, kind, slug, title in rows[:limit]
    ]
    if not paged:
        return items
    next_cursor = None
    if len(rows) > limit:
        last = items[-1]
        next_cursor = f"{last['created_at'].isoformat()}/{last['id']}"
    return {"items": items, "next_cursor": next_cursor}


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
    independent = await require_review(session, lock=False)
    reviewers = await people(
        session,
        exclude=await contributors(session, c, row) if independent and row else None,
        independent=independent,
        translated=bool(row and row.data["translations"]),
    )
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
            "meta": (t.meta or {}) if t else {},
            "published": bool(t and t.status == "published"),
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
        "live_published": c.status == "published",
        "can_edit": can_edit(user, c),
        "languages": languages,
        "people": reviewers,
        "require_independent_review": independent,
        "can_approve": (
            any(p["id"] == user.user_id for p in reviewers)
            and bool(row and row.state == "review" and row.assignee in (None, user.user_id))
        ),
        "review_valid": (
            not independent
            or not row
            or row.state not in ("approved", "scheduled")
            or any(p["id"] == row.reviewer for p in reviewers)
        ),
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
    token, expires = create_content_preview_token(
        kind, slug, get_settings(), content_id=c.id, revision=row.id
    )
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
    definition = await content_type_definition(session, get_settings(), c.content_type_id)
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
            fields=identify_fields_or_422(definition, value["fields"], previous=data["fields"]),
            meta=value["meta"], source_revision=number, translations={},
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
            restored = identify_fields_or_422(
                definition, target["fields"], source=data["fields"], previous=t.fields if t else None
            )
            data["translations"][code] = translation_snapshot(
                t, loc, restored, data, user, status=target["status"], meta=target["meta"]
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
        fields = prepare_fields_for_write(
            definition, change.fields, source=data["fields"],
            previous=prev["fields"] if prev else t.fields if t else None,
        )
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
            fields=identify_fields_or_422(definition, change.fields, previous=data["fields"]),
            meta=change.meta if change.meta is not None else data["meta"],
        )
    authors = await contributors(session, c, current) if current else set()
    if not current and c.status != "published" and c.version > 1:
        # Ordinary draft saves may involve more than the first and last writer.
        last_release = await session.scalar(
            select(func.max(ContentVersion.version)).where(
                ContentVersion.content_id == c.id,
                ContentVersion.status == "published",
            )
        )
        authors.update(
            await session.scalars(
                select(ContentVersion.created_by).distinct().where(
                    ContentVersion.content_id == c.id,
                    ContentVersion.version > (last_release or 0),
                    ContentVersion.created_by.is_not(None),
                )
            )
        )
    if change.action in ("restore", "undo"):
        authors.update(await contributors(session, c, old))
    authors.add(user.user_id)
    data["contributors"] = sorted(authors)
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
        if row.assignee and row.assignee in await contributors(session, c, row) and await require_review(session):
            row.assignee = None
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


async def validate(session, c, row, *, confirmed: list[str] | None = None):
    ensure(c.version == row.base_version)
    definition = await content_type_definition(session, get_settings(), c.content_type_id)
    validate_fields_or_422(definition, row.data["fields"])
    checks = []
    for code, part in row.data["translations"].items():
        ensure(
            same_translation_fields(
                part["source"], row.data["fields"], shared_names(definition["fields"])
            ),
            "Review translation against the new source: " + code,
        )
        loc, t = await language(session, c, code)
        ensure(
            loc.id == part["locale_id"] and identity(t) == (part["id"], part["version"]),
            "Translation changed: " + code,
        )
        translated = validate_fields_or_422(definition, part["fields"], translation=True)
        original = c.fields
        if t and t.source_version and t.source_version != c.version:
            original = await session.scalar(select(ContentVersion.fields).where(
                ContentVersion.content_id == c.id,
                ContentVersion.version == t.source_version,
            )) or c.fields
        checks.extend(
            {"locale": code, **item}
            for item in retained_number_checks(
                original, row.data["fields"], translated, shared_names(definition["fields"])
            )
        )
    await verify_numbers(session, row, checks, confirmed)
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
    independent = await check_review(session, c, row)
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
    if independent:
        ensure(
            fields == row.data["fields"] and meta == row.data["meta"],
            "Plugin changed approved fields. Review the resulting changes before release.",
        )
    previous = c.status
    c.fields = prepare_fields_for_write(definition, fields, previous=c.fields)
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
        t.fields = prepare_fields_for_write(
            definition, part["fields"], previous=t.fields, source=c.fields
        )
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
            independent = await require_review(session)
            if independent:
                require(change.assignee not in await contributors(session, c, row))
            reviewers = await people(
                session, independent=independent, translated=bool(row.data["translations"])
            )
            ensure(
                any(p["id"] == change.assignee for p in reviewers),
                "Reviewer unavailable",
            )
        row.assignee = change.assignee
    elif action == "submit":
        require(contributor)
        ensure(row.state in ("editing", "changes"))
        await validate(session, c, row, confirmed=change.number_confirmations)
        row.state = "review"
    elif action in ("approve", "request_changes"):
        require(editor and (not row.assignee or user.user_id == row.assignee))
        ensure(row.state == "review")
        if action == "approve":
            if await require_review(session):
                require(user.user_id not in await contributors(session, c, row))
                require(eligible(user.permissions, bool(row.data["translations"])))
            await validate(session, c, row)
        row.state = "approved" if action == "approve" else "changes"
        row.note = change.note
        row.reviewer = user.user_id
    elif action == "reopen":
        require(editor or (row.state == "review" and contributor))
        ensure(row.state in ("review", "approved"))
        row.state = "editing"
        row.reviewer = None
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
        await check_review(session, c, row)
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
        payload = {"revision": row.number, "assignee": row.assignee, "state": row.state}
        if change.action == "submit" and change.number_confirmations:
            payload.update(submission_evidence(change.number_confirmations, change.expected_lock))
        record_audit(
            session,
            user,
            "editorial." + change.action,
            "content",
            c.id,
            payload,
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
