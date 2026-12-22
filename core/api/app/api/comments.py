"""Public threads for published content and a separate moderation queue."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.admin import load_site_settings
from app.config import Settings, get_settings
from app.core.webhooks import WebhookEvent
from app.db.core_models import Content
from app.db.models.comment import Comment
from app.db.session import get_session
from app.security.auth import TokenData, require_permission
from app.services.audit import record_audit, request_ip
from app.services.events import emit_webhook_events

router = APIRouter()
Session = Annotated[AsyncSession, Depends(get_session)]
Moderator = Annotated[TokenData, Depends(require_permission("comments:moderate"))]
Status = Literal["pending", "approved", "rejected"]


class Submission(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    author: str = Field(min_length=1, max_length=80, pattern=r"^[^\x00-\x1f]+$")
    body: str = Field(min_length=1, max_length=3000, pattern=r"^[^\x00]+$")


class Decision(BaseModel):
    status: Literal["approved", "rejected"]
    expected_status: Status


class PublicComment(BaseModel):
    id: str
    author: str
    body: str
    created_at: datetime


class Thread(BaseModel):
    enabled: bool
    items: list[PublicComment]
    total: int


class QueueItem(PublicComment):
    status: Status
    slug: str
    content_type_id: str


class Queue(BaseModel):
    items: list[QueueItem]
    total: int


def public_thread(content_type: str, slug: str):
    return select(Content).where(
        Content.content_type_id == content_type, Content.slug == slug, Content.status == "published"
    )


async def notify(
    session: AsyncSession,
    background: BackgroundTasks,
    event: str,
    item: Comment,
    content: Content,
    state: str,
) -> None:
    # Do not forward unreviewed text or author names to third parties.
    await emit_webhook_events(
        session,
        background,
        [event],
        "comment",
        item.id,
        {
            "id": item.id,
            "status": state,
            "content_id": content.id,
            "content_type_id": content.content_type_id,
            "slug": content.slug,
        },
    )


@router.get("/{content_type}/{slug}")
async def thread(
    content_type: str,
    slug: str,
    response: Response,
    session: Session,
    settings: Settings = Depends(get_settings),
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
) -> Thread:
    response.headers["Cache-Control"] = "no-store"
    if not load_site_settings(settings).commentsEnabled:
        return Thread(enabled=False, items=[], total=0)
    content = await session.scalar(public_thread(content_type, slug))
    if content is None:
        raise HTTPException(404, "Content not found")
    filters = (Comment.content_id == content.id, Comment.status == "approved")
    total = await session.scalar(select(func.count(Comment.id)).where(*filters))
    rows = await session.scalars(
        select(Comment)
        .where(*filters)
        .order_by(Comment.created_at.desc(), Comment.id)
        .offset(offset)
        .limit(limit)
    )
    return Thread(
        enabled=True,
        items=[PublicComment.model_validate(c, from_attributes=True) for c in rows],
        total=total or 0,
    )


@router.post("/{content_type}/{slug}", status_code=201)
async def submit(
    content_type: str,
    slug: str,
    data: Submission,
    background: BackgroundTasks,
    session: Session,
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    if not load_site_settings(settings).commentsEnabled:
        raise HTTPException(403, "Comments disabled")
    content = await session.scalar(public_thread(content_type, slug).with_for_update())
    if content is None:
        raise HTTPException(404, "Content not found")
    item = Comment(content_id=content.id, author=data.author, body=data.body)
    session.add(item)
    await session.flush()
    await notify(session, background, WebhookEvent.COMMENT_CREATED, item, content, item.status)
    return {"id": item.id, "status": item.status}


@router.get("")
async def moderation_queue(
    session: Session,
    current_user: Moderator,
    status: Status = "pending",
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
) -> Queue:
    query = select(Comment, Content).join(Content).where(Comment.status == status)
    total = await session.scalar(select(func.count(Comment.id)).where(Comment.status == status))
    rows = await session.execute(
        query.order_by(Comment.created_at.desc(), Comment.id).offset(offset).limit(limit)
    )
    return Queue(
        total=total or 0,
        items=[
            QueueItem(
                id=item.id,
                author=item.author,
                body=item.body,
                created_at=item.created_at,
                status=item.status,
                slug=content.slug,
                content_type_id=content.content_type_id,
            )
            for item, content in rows
        ],
    )


async def find_comment(session: AsyncSession, comment_id: str):
    row = (
        await session.execute(
            select(Comment, Content).join(Content).where(Comment.id == comment_id)
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(404, "Comment not found")
    return row


@router.patch("/{comment_id}")
async def moderate(
    comment_id: str,
    data: Decision,
    background: BackgroundTasks,
    request: Request,
    session: Session,
    current_user: Moderator,
) -> dict[str, str]:
    item, content = await find_comment(session, comment_id)
    if data.status == data.expected_status:
        raise HTTPException(409, "Comment is already in that state")
    changed = await session.execute(
        update(Comment)
        .where(Comment.id == item.id, Comment.status == data.expected_status)
        .values(status=data.status)
    )
    if not changed.rowcount:
        raise HTTPException(409, "Comment has changed, refresh the queue")
    event = (
        WebhookEvent.COMMENT_APPROVED
        if data.status == "approved"
        else WebhookEvent.COMMENT_REJECTED
    )
    record_audit(
        session,
        current_user,
        "comment.moderate",
        "comment",
        item.id,
        {"from": data.expected_status, "to": data.status},
        ip=request_ip(request),
    )
    await notify(session, background, event, item, content, data.status)
    return {"id": item.id, "status": data.status}


@router.delete("/{comment_id}", status_code=204)
async def remove(
    comment_id: str,
    expected_status: Status,
    background: BackgroundTasks,
    request: Request,
    session: Session,
    current_user: Moderator,
) -> None:
    item, content = await find_comment(session, comment_id)
    removed = await session.execute(
        delete(Comment).where(Comment.id == item.id, Comment.status == expected_status)
    )
    if not removed.rowcount:
        raise HTTPException(409, "Comment has changed, refresh the queue")
    record_audit(
        session,
        current_user,
        "comment.delete",
        "comment",
        item.id,
        {"status": expected_status},
        ip=request_ip(request),
    )
    await notify(session, background, WebhookEvent.COMMENT_DELETED, item, content, expected_status)
