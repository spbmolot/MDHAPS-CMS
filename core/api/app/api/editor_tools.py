"""Session-only planning and discussions, separate from public reader comments."""

from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import and_, case, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.exc import StaleDataError

from app.api import content, editorial
from app.config import get_settings
from app.core.datetimes import normalize_datetime_to_utc, utc_now
from app.db.core_models import Content, User
from app.db.models.editor_tools import Discussion, DiscussionReply
from app.db.models.editorial import EditorialRevision as Revision
from app.db.repositories.content import ContentRepository
from app.db.session import get_session
from app.security.auth import TokenData, bearer_token, require_human_user
from app.services import discussion_anchors
from app.services.audit import record_audit
from app.services.block_identity import block_paths
from app.services.editor_search import title_match
from app.services.publication import ContentUpdate

router = APIRouter()
Session = Annotated[AsyncSession, Depends(get_session)]
Member = Annotated[TokenData, Depends(require_human_user)]
PAGE_SIZE = 80


@router.get("/editor-content/{content_type}")
async def editor_content(
    content_type: str,
    session: Session,
    user: Member,
    q: str = Query("", max_length=255),
    status: Literal["draft", "published"] | None = None,
    page: int = Query(1, ge=1, le=2_000_000_000),
    limit: int = Query(10, ge=1, le=100),
) -> dict:
    """Search the whole collection and return only the columns used by the editor list."""
    editorial.require(
        any(user.can(p) for p in ("content:read", "versions:read", "translations:read"))
    )
    if "\0" in content_type:
        raise HTTPException(422, "Invalid content type")
    if not content.can_see_drafts(user):
        status = "published"
    title = Content.fields["title"].as_string()
    query = select(Content.id, Content.created_at).where(Content.content_type_id == content_type)
    if status:
        query = query.where(Content.status == status)
    if term := q.strip():
        query = query.where(await title_match(session, term, title, Content.slug))

    result = await session.execute(
        ContentRepository(session).page_with_total(
            query,
            (page - 1) * limit,
            limit,
            Content.id,
            Content.slug,
            title.label("title"),
            Content.created_by,
            Content.status,
            Content.version,
            Content.publish_at,
            Content.unpublish_at,
            Content.updated_at,
            materialize=bool(term),
        )
    )
    items = []
    total = 0
    for row in result:
        total = row.total
        if row.id is not None:
            items.append(
                {
                    "id": row.id,
                    "slug": row.slug,
                    "title": str(row.title or row.slug)[:500],
                    "created_by": row.created_by,
                    "status": row.status,
                    "version": row.version,
                    "publish_at": normalize_datetime_to_utc(row.publish_at),
                    "unpublish_at": normalize_datetime_to_utc(row.unpublish_at),
                    "updated_at": normalize_datetime_to_utc(row.updated_at),
                }
            )
    return {
        "items": items,
        "total": total,
        "page": page,
        "pages": (total + limit - 1) // limit,
        "limit": limit,
    }


@router.get("/calendar")
async def calendar(
    session: Session,
    user: Member,
    start: AwareDatetime,
    end: AwareDatetime,
    queue: bool = False,
    page: int = Query(1, ge=1, le=1_000_000),
    q: str = Query("", max_length=255),
    limit: int = Query(PAGE_SIZE, ge=1, le=PAGE_SIZE),
    planned: bool = False,
) -> dict:
    """Page by material, not by date. Return both ends of a window when visible."""
    editorial.require(user.can("content:read"))
    start, end = normalize_datetime_to_utc(start), normalize_datetime_to_utc(end)
    if not timedelta() < end - start <= timedelta(days=45):
        raise HTTPException(422, "Supply a calendar window of at most 45 days")

    def visible(column):
        return and_(column >= start, column < end)

    publisher = user.can("content:publish")
    title = Content.fields["title"].as_string()
    revision_title = Revision.data["fields"]["title"].as_string()
    query = select(
        Content.id,
        Content.slug,
        Content.content_type_id,
        Content.version,
        Content.status,
        title.label("title"),
        Content.publish_at,
        Content.unpublish_at,
        Content.published_at,
        Revision.id.label("revision_id"),
        Revision.lock,
        Revision.number,
        Revision.state,
        revision_title.label("revision_title"),
        (Revision.data["translations"].as_string() == "{}").label("no_translations"),
        Revision.base_version,
        Revision.publish_at.label("release"),
    ).outerjoin(
        Revision, and_(Revision.content_id == Content.id, Revision.state.not_in(editorial.CLOSED))
    )
    if not publisher:
        owned = Content.created_by == user.user_id
        assigned = or_(Revision.author == user.user_id, Revision.assignee == user.user_id)
        query = query.where(or_(owned, assigned))
        # A former reviewer can retain the assignment after a role change.
        # Check access to the working copy before returning its title and lock.
        if not any(user.can(p) for p in ("content:preview", "translations:write", "content:write")):
            query = query.where(
                or_(Revision.id.is_(None), and_(owned, user.can("content:write:own")))
            )
    release = and_(Revision.state == "scheduled", visible(Revision.publish_at))
    if queue:
        query = query.where(
            or_(
                and_(
                    Content.status == "draft", Content.publish_at.is_(None), Revision.id.is_(None)
                ),
                and_(
                    Revision.state == "approved",
                    Revision.base_version == Content.version,
                    Content.publish_at.is_(None),
                ),
            )
        )
    else:
        # Combining an outer-joined revision and content dates in a single OR
        # forces a scan of the entire archive. Let each side use its date indexes.
        dated = select(Content.id).where(
            or_(
                and_(Content.status == "draft", visible(Content.publish_at)),
                and_(not planned, Content.status == "published", visible(Content.published_at)),
                visible(Content.unpublish_at),
            )
        )
        candidates = dated.union(select(Revision.content_id).where(release)).subquery()
        query = query.join(candidates, candidates.c.id == Content.id)
    if term := q.strip():
        # Only search working titles that this user can see in the current view.
        shown = case((Revision.state == "approved" if queue else release, revision_title))
        query = query.where(await title_match(session, term, title, Content.slug, shown))
    if not queue:
        # Past entries can fill an entire month. Keep upcoming events on
        # the first pages even when many articles have just been edited.
        future = or_(
            and_(Content.status == "draft", visible(Content.publish_at)),
            visible(Content.unpublish_at),
            release,
        )
        query = query.order_by(case((future, 0), else_=1))
    rows = (
        await session.execute(
            query.order_by(Content.updated_at.desc(), Content.id)
            .offset((page - 1) * limit)
            .limit(limit + 1)
        )
    ).all()
    items = []
    for row in rows[:limit]:
        base = {
            "id": row.id,
            "slug": row.slug,
            "type": row.content_type_id,
            "version": row.version,
            "title": str(row.title or row.slug)[:250],
        }
        if row.state and (
            (queue and row.state == "approved") or (not queue and row.state == "scheduled")
        ):
            at = normalize_datetime_to_utc(row.release)
            if queue or (at and start <= at < end):
                items.append(
                    {
                        **base,
                        "title": str(row.revision_title or row.slug)[:250],
                        "event": "revision",
                        "at": at,
                        "revision_id": row.revision_id,
                        "number": row.number,
                        "lock": row.lock,
                        "editable": publisher
                        and row.base_version == row.version
                        and (row.no_translations or user.can("translations:publish")),
                        "cancelable": publisher and row.state == "scheduled",
                    }
                )
        if queue:
            if not row.state:
                items.append(
                    {
                        **base,
                        "event": "publish",
                        "at": None,
                        "editable": publisher,
                        "cancelable": False,
                    }
                )
            continue
        for event, value in (
            ("unpublish", row.unpublish_at),
            ("publish", row.publish_at)
            if row.status == "draft"
            else ("published", row.published_at),
        ):
            if planned and event == "published":
                continue
            at = normalize_datetime_to_utc(value)
            if at and start <= at < end:
                editable = publisher and not row.state and event != "published"
                items.append(
                    {**base, "event": event, "at": at, "editable": editable, "cancelable": editable}
                )
    return {"items": items, "more": len(rows) > limit}


class Move(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event: Literal["publish", "unpublish", "revision"]
    expected_version: int = Field(ge=1, strict=True)
    revision_id: str | None = None
    lock: int | None = Field(None, ge=1, strict=True)
    at: AwareDatetime | None


@router.post("/calendar/{content_id}")
async def move(
    content_id: str,
    data: Move,
    request: Request,
    background: BackgroundTasks,
    session: Session,
    user: Member,
    token: str | None = Depends(bearer_token),
) -> dict:
    """Reuse the workflow and ordinary save paths, including validation, locks and audit."""
    editorial.require(user.can("content:publish"))
    when = normalize_datetime_to_utc(data.at)
    if when and when <= utc_now():
        raise HTTPException(422, "Choose a future date")
    c = await session.get(Content, content_id, with_for_update=True)
    if not c:
        raise HTTPException(404, "Material not found")
    content.check_version(c, data.expected_version)
    last = await editorial.head(session, c)
    if data.event == "revision":
        editorial.ensure(last and data.revision_id == last.id and data.lock == last.lock)
        action = (
            "cancel" if not when else ("reschedule" if last.state == "scheduled" else "schedule")
        )
        await editorial.change_revision(
            c.content_type_id,
            c.slug,
            editorial.Change(
                action=action,
                expected_id=last.id,
                expected_lock=last.lock,
                base_version=c.version,
                publish_at=when,
            ),
            background,
            session,
            user,
        )
    else:
        # Direct writes bump the source version and would invalidate an open working copy.
        editorial.ensure(not last or last.state in editorial.CLOSED)
        editorial.ensure(not data.revision_id and data.lock is None)
        if data.event == "publish":
            editorial.ensure(c.status == "draft" and (when or c.publish_at))
            change = ContentUpdate(expected_version=c.version, publish_at=when)
        else:
            editorial.ensure(c.unpublish_at is not None)
            change = ContentUpdate(expected_version=c.version, unpublish_at=when)
        await content.update_content(
            c.content_type_id,
            c.slug,
            change,
            background,
            request,
            session,
            get_settings(),
            user,
            token,
        )
    record_audit(
        session,
        user,
        "calendar.move",
        "content",
        c.id,
        {"event": data.event, "at": when, "revision": data.revision_id},
    )
    return {"ok": True}


class Message(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    body: str = Field(min_length=1, max_length=2000)

    @field_validator("body")
    @classmethod
    def printable(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("Invalid message")
        return value


class NewDiscussion(Message):
    path: str = Field(min_length=1, max_length=512)
    source_version: int = Field(ge=1, strict=True)
    revision_id: str | None = None
    locale: str = Field("", max_length=10)


class Reply(Message):
    lock: int = Field(ge=1, strict=True)


class Resolution(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resolved: bool = Field(strict=True)
    lock: int = Field(ge=1, strict=True)


def _targets(fields, values, prefix="", label="", block=None):
    """The same dotted field and index paths used by ContentFields and the diff viewer."""
    for item in fields:
        path = prefix + item["name"]
        text = label + (item.get("label") or item["name"])
        yield {"path": path, "label": text, "block_type": block}
        value = values.get(item["name"]) if isinstance(values, dict) else None
        if item["type"] == "object":
            yield from _targets(item.get("children", []), value, path + ".", text + " / ", block)
        elif item["type"] in ("blocks", "array") and isinstance(value, list):
            for index, entry in enumerate(value):
                child_path = f"{path}.{index}"
                title = f"{text} / {index+1}"
                block_type = block
                if item["type"] == "blocks":
                    block_type = entry.get("type") if isinstance(entry, dict) else None
                    definition = next(
                        (v for v in item.get("block_types", []) if v["name"] == block_type), None
                    )
                    if not definition:
                        continue
                    title += " · " + (definition.get("label") or block_type)
                else:
                    definition = item.get("item") or {}
                yield {"path": child_path, "label": title, "block_type": block_type}
                yield from _targets(
                    definition.get("children") or [],
                    entry,
                    child_path + ".",
                    title + " / ",
                    block_type,
                )


async def _material(session: AsyncSession, user: TokenData, key: str) -> Content:
    editorial.require(user.can("content:read"))
    material = await session.get(Content, key)
    if not material:
        raise HTTPException(404, "Material not found")
    editorial.require(editorial.can_open(user, material))
    return material


async def _anchors(session, c, revision_id, locale):
    revision = await editorial.selected(session, c, revision_id) if revision_id else None
    fields = revision.data["fields"] if revision else c.fields
    if locale:
        part = revision and revision.data.get("translations", {}).get(locale)
        if not part:
            return revision, [], [], {}
        fields = part["fields"]
    definition = await content.content_type_definition(session, get_settings(), c.content_type_id)
    schema = definition["fields"]
    if locale:
        # Keep in sync with the working copy's translatableTypes.
        kinds = {"text", "textarea", "richtext", "object", "array", "blocks"}
        schema = [field for field in schema if field["type"] in kinds]
    return revision, list(_targets(schema, fields)), schema, block_paths(schema, fields)


def _can_resolve(user, thread):
    return user.user_id == thread.author or user.can("content:publish")


@router.get("/editor-discussions/{content_id}")
async def discussions(
    content_id: str,
    session: Session,
    user: Member,
    revision: str | None = Query(None, max_length=100),
    locale: str = Query("", max_length=10),
    page: int = Query(1, ge=1, le=1_000_000),
) -> dict:
    c = await _material(session, user, content_id)
    row, targets, schema, blocks = await _anchors(session, c, revision, locale)
    threads = list(
        await session.scalars(
            select(Discussion)
            .where(Discussion.content_id == c.id, Discussion.locale == locale)
            .options(selectinload(Discussion.replies))
            .order_by(Discussion.updated_at.desc(), Discussion.id)
            .offset((page - 1) * 20)
            .limit(21)
        )
    )
    current_paths = await discussion_anchors.resolve(
        session,
        c.id,
        schema,
        blocks,
        targets,
        threads[:20],
        row.id if row else None,
        row.base_version if row else c.version,
    )
    ids = {who for thread in threads for who in (thread.author, thread.resolved_by) if who}
    ids.update(reply.author for thread in threads for reply in thread.replies)
    names = (
        dict((await session.execute(select(User.id, User.username).where(User.id.in_(ids)))).all())
        if ids
        else {}
    )

    def message(row):
        return {
            "body": row.body,
            "author": names.get(row.author),
            "created_at": normalize_datetime_to_utc(row.created_at),
        }

    return {
        "source_version": row.base_version if row else c.version,
        "targets": targets,
        "more": len(threads) > 20,
        "items": [
            {
                **message(thread),
                "id": thread.id,
                "lock": thread.lock,
                "source_version": thread.source_version,
                "revision_id": thread.revision_id,
                "revision_number": thread.revision_number,
                "path": thread.path,
                "current_path": current_paths.get(thread.id),
                "block_type": thread.block_type,
                "resolved_at": normalize_datetime_to_utc(thread.resolved_at),
                "resolved_by": names.get(thread.resolved_by),
                "can_resolve": _can_resolve(user, thread),
                "replies": [message(reply) for reply in thread.replies],
            }
            for thread in threads[:20]
        ],
    }


@router.post("/editor-discussions/{content_id}", status_code=201)
async def start_discussion(
    content_id: str, data: NewDiscussion, session: Session, user: Member
) -> dict:
    c = await _material(session, user, content_id)
    row, targets, _, blocks = await _anchors(session, c, data.revision_id, data.locale)
    editorial.ensure((row.base_version if row else c.version) == data.source_version)
    target = next((x for x in targets if x["path"] == data.path), None)
    if not target:
        raise HTTPException(422, "Field unavailable on this snapshot")
    block_id, suffix = discussion_anchors.anchor(blocks, data.path, target["block_type"])
    thread = Discussion(
        block_id=block_id,
        block_suffix=suffix,
        content_id=c.id,
        source_version=data.source_version,
        revision_id=row.id if row else None,
        revision_number=row.number if row else None,
        locale=data.locale,
        author=user.user_id,
        path=data.path,
        block_type=target["block_type"],
        body=data.body,
        created_at=utc_now(),
        updated_at=utc_now(),
    )
    session.add(thread)
    try:
        await session.flush()
    except IntegrityError as exc:
        raise content.version_conflict() from exc
    record_audit(
        session,
        user,
        "discussion.start",
        "content",
        c.id,
        {"thread": thread.id, "path": thread.path},
    )
    return {"id": thread.id}


async def _thread(session, user, key, lock):
    thread = await session.get(Discussion, key)
    if not thread:
        raise HTTPException(404, "Discussion not found")
    await _material(session, user, thread.content_id)
    editorial.ensure(thread.lock == lock)
    return thread


async def _finish(session, user, thread, action):
    thread.updated_at = utc_now()
    try:
        await session.flush()
    except (StaleDataError, IntegrityError) as exc:
        raise content.version_conflict() from exc
    record_audit(
        session, user, "discussion." + action, "content", thread.content_id, {"thread": thread.id}
    )
    return {"id": thread.id, "lock": thread.lock}


@router.post("/editor-discussions/{thread_id}/reply", status_code=201)
async def reply(thread_id: str, data: Reply, session: Session, user: Member) -> dict:
    thread = await _thread(session, user, thread_id, data.lock)
    editorial.ensure(not thread.resolved_at)
    session.add(
        DiscussionReply(
            discussion_id=thread.id, author=user.user_id, body=data.body, sequence=thread.lock
        )
    )
    return await _finish(session, user, thread, "reply")


@router.post("/editor-discussions/{thread_id}/resolve")
async def resolve(thread_id: str, data: Resolution, session: Session, user: Member) -> dict:
    thread = await _thread(session, user, thread_id, data.lock)
    editorial.require(_can_resolve(user, thread))
    editorial.ensure(bool(thread.resolved_at) != data.resolved)
    thread.resolved_at = utc_now() if data.resolved else None
    thread.resolved_by = user.user_id if data.resolved else None
    return await _finish(session, user, thread, "resolve" if data.resolved else "reopen")
