"""Side effects of content and media changes: cache, search, theme revalidation, webhooks, plugins.

Webhook rows are staged in the same transaction as the resource change.
Only the network calls run in background tasks after commit. Each step
is isolated so a failing endpoint does not interrupt the other consumers.
"""

from collections.abc import Awaitable
from typing import Any

from fastapi import BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import content_cache
from app.core.logging import get_logger
from app.core.webhooks import WebhookEvent
from app.db.core_models import Content, Media
from app.services.plugins import run_after_hook
from app.services.search_indexer import content_to_dict
from app.services.sync_jobs import deliver_background, enqueue_content
from app.services.webhook_delivery import get_webhook_delivery_service

logger = get_logger(__name__)


async def _step(name: str, action: Awaitable[Any], **context: Any) -> None:
    try:
        await action
    except Exception as e:  # noqa: BLE001 - one failing side effect must not stop the rest
        logger.error("Event side effect failed", step=name, error=str(e), **context)


async def emit_webhook_events(
    session: AsyncSession,
    background: BackgroundTasks,
    events: list[str],
    resource_type: str,
    resource_id: str,
    data: dict[str, Any],
) -> None:
    """Stage notifications alongside their resource, then send after commit."""
    service = get_webhook_delivery_service()
    deliveries = await service.enqueue(session, events, resource_type, resource_id, data)
    for ids in deliveries.values():
        if ids:
            background.add_task(service.deliver_pending, ids)


def status_events(old_status: str | None, new_status: str) -> list[str]:
    """Extra webhook events for a publish status transition."""
    if old_status != "published" and new_status == "published":
        return [WebhookEvent.CONTENT_PUBLISHED]
    if old_status == "published" and new_status != "published":
        return [WebhookEvent.CONTENT_UNPUBLISHED]
    return []


async def handle_content_event(
    deliveries: dict[str, list[str]], content: dict[str, Any], previous_slug: str | None = None
) -> None:
    content_id = content["id"]
    # Plugins cannot otherwise tell which address a renamed entry had before this save.
    renamed = previous_slug and previous_slug != content["slug"]
    payload = {**content, "previous_slug": previous_slug} if renamed else content

    await _step("cache", content_cache.delete(content_id), content_id=content_id)

    webhooks = get_webhook_delivery_service()
    for event, ids in deliveries.items():
        await _step(
            "webhooks",
            webhooks.deliver_pending(ids),
            content_id=content_id,
            event=event,
        )
        await _step("plugins", run_after_hook(event, payload), content_id=content_id, event=event)


async def emit_content_event(
    session: AsyncSession,
    background: BackgroundTasks,
    event: str,
    content: Content,
    *,
    previous_status: str | None = None,
    previous_slug: str | None = None,
    dispatch_sync: bool = True,
) -> None:
    """Schedule side effects for a content change (snapshot taken now, run after commit)."""
    snapshot = content_to_dict(content)
    events = [event]
    if event in (WebhookEvent.CONTENT_CREATED, WebhookEvent.CONTENT_UPDATED):
        events += status_events(previous_status, content.status)
    deliveries = await get_webhook_delivery_service().enqueue(
        session, events, "content", content.id, snapshot
    )
    # A save of an existing draft at the same address cannot change the
    # public page. Keep search/version tracking and any pending withdrawal.
    draft_edit = (
        event == WebhookEvent.CONTENT_UPDATED
        and previous_status == content.status == "draft"
        and previous_slug == content.slug
    )
    jobs = enqueue_content(
        session,
        snapshot,
        previous_slug,
        deleted=event == WebhookEvent.CONTENT_DELETED,
        refresh_theme=not draft_edit,
    )
    if dispatch_sync:
        background.add_task(deliver_background, *jobs)
    background.add_task(handle_content_event, deliveries, snapshot, previous_slug)


def media_to_dict(media: Media) -> dict[str, Any]:
    return {
        "id": media.id,
        "filename": media.filename,
        "mime_type": media.mime_type,
        "size": media.size,
        "url": media.url,
        "folder": media.folder,
        "alt_text": media.alt_text,
        "caption": media.caption,
        "focal_point": media.focal_point,
        "uploaded_by": media.uploaded_by,
    }


async def handle_media_event(event: str, media: dict[str, Any], ids: list[str]) -> None:
    await _step(
        "webhooks",
        get_webhook_delivery_service().deliver_pending(ids),
        media_id=media["id"],
        event=event,
    )
    await _step("plugins", run_after_hook(event, media), media_id=media["id"], event=event)


async def emit_media_event(
    session: AsyncSession, background: BackgroundTasks, event: str, media: Media
) -> None:
    snapshot = media_to_dict(media)
    deliveries = await get_webhook_delivery_service().enqueue(
        session, [event], "media", media.id, snapshot
    )
    background.add_task(handle_media_event, event, snapshot, deliveries[event])
