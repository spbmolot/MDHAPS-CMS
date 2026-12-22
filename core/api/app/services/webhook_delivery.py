"""Webhook delivery service with retry logic"""

import asyncio
from datetime import datetime, timedelta
from typing import Any
from uuid import uuid4

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.core.datetimes import utc_now
from app.core.logging import get_logger
from app.core.webhooks import (
    calculate_next_retry_time,
    create_webhook_payload,
    send_webhook,
)
from app.db.models.webhook import Webhook, WebhookDelivery
from app.db.session import get_session_context

logger = get_logger(__name__)

# Keep the whole HTTP exchange (including DNS and streaming) shorter than the
# lease. A crashed worker leaves a pending row visible again after the lease.
SEND_TIMEOUT_SECONDS = 30
DELIVERY_LEASE = timedelta(seconds=60)


def _due(now: datetime) -> ColumnElement[bool]:
    # A new pending row has no deadline. For an in-flight request next_retry_at
    # is its lease expiry, and for a failed request it is the backoff deadline.
    return WebhookDelivery.status.in_(("pending", "retrying")) & or_(
        WebhookDelivery.next_retry_at.is_(None),
        WebhookDelivery.next_retry_at <= now,
    )


class WebhookDeliveryService:
    """Service for webhook delivery and retry management"""

    def __init__(self):
        self.running = False
        self.tasks: list[asyncio.Task] = []

    async def start(self) -> None:
        """Start webhook delivery worker"""
        if self.running:
            logger.warning("Webhook delivery service already running")
            return

        self.running = True
        logger.info("Starting webhook delivery service")

        # Start retry worker
        self.tasks = [
            asyncio.create_task(self._retry_worker()),
        ]

        logger.info("Webhook delivery service started")

    async def stop(self) -> None:
        """Stop webhook delivery worker"""
        if not self.running:
            return

        self.running = False
        logger.info("Stopping webhook delivery service")

        # Cancel all tasks
        for task in self.tasks:
            task.cancel()

        await asyncio.gather(*self.tasks, return_exceptions=True)
        self.tasks.clear()

        logger.info("Webhook delivery service stopped")

    async def enqueue(
        self,
        session: AsyncSession,
        events: list[str],
        resource_type: str,
        resource_id: str,
        data: dict[str, Any],
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, list[str]]:
        """Stage deliveries in the caller's transaction. Never commit or send here."""
        # Keep even events without subscribers: plugins also consume this event list.
        deliveries: dict[str, list[str]] = {event: [] for event in events}
        active = await session.scalars(select(Webhook).where(Webhook.is_active.is_(True)))
        # JSON containment differs on SQLite and PostgreSQL. Read subscriptions once.
        webhooks = [w for w in active if not w.filters or self._matches_filters(data, w.filters)]
        for event, ids in deliveries.items():
            subscribers = [w for w in webhooks if event in (w.events or [])]
            if not subscribers:
                continue
            payload = create_webhook_payload(event, resource_type, resource_id, data, metadata)
            event_id = f"{event}:{resource_id}:{utc_now().timestamp()}"
            for webhook in subscribers:
                delivery = WebhookDelivery(
                    id=str(uuid4()),
                    webhook_id=webhook.id,
                    event_type=event,
                    event_id=event_id,
                    payload=payload,
                    created_at=utc_now(),
                )
                session.add(delivery)
                ids.append(delivery.id)
        return deliveries

    async def deliver_pending(self, delivery_ids: list[str]) -> None:
        """Fast path after commit. The recovery worker may already own the rows."""
        await asyncio.gather(*(self._deliver_webhook(key) for key in delivery_ids))

    async def trigger_webhooks(
        self,
        event_type: str,
        resource_type: str,
        resource_id: str,
        data: dict[str, Any],
        metadata: dict[str, Any] | None = None,
    ) -> list[str]:
        """Manually trigger an event outside a resource transaction."""
        async with get_session_context() as session:
            queued = await self.enqueue(
                session, [event_type], resource_type, resource_id, data, metadata
            )
            await session.commit()
        await self.deliver_pending(queued[event_type])
        return queued[event_type]

    async def _claim(self, delivery_id: str) -> tuple[Webhook, WebhookDelivery] | None:
        """Acquire the lease atomically and commit before doing network I/O."""
        now = utc_now()
        async with get_session_context() as session:
            delivery = await session.scalar(
                update(WebhookDelivery)
                .where(WebhookDelivery.id == delivery_id, _due(now))
                .values(status="pending", next_retry_at=now + DELIVERY_LEASE)
                .returning(WebhookDelivery)
            )
            if delivery is None:
                return None

            webhook = await session.get(Webhook, delivery.webhook_id)
            if not webhook or not webhook.is_active:
                delivery.error_message = "Webhook deactivated or deleted"
            elif delivery.attempt_count >= delivery.max_attempts:
                # A worker died while handling the last allowed attempt.
                delivery.error_message = "Final delivery attempt interrupted"
                await session.execute(
                    update(Webhook)
                    .where(Webhook.id == webhook.id)
                    .values(last_failure_at=now, failure_count=Webhook.failure_count + 1)
                )
            else:
                delivery.attempt_count += 1
                delivery.first_attempted_at = delivery.first_attempted_at or now
                delivery.last_attempted_at = now
                await session.commit()
                return webhook, delivery

            delivery.status = "failed"
            delivery.completed_at = now
            delivery.next_retry_at = None
            await session.commit()
            logger.warning(
                "Webhook delivery stopped",
                delivery_id=delivery.id,
                reason=delivery.error_message,
            )
            return None

    async def _finish(
        self, delivery: WebhookDelivery, success: bool, status_code: int | None, error: str | None
    ) -> None:
        now = utc_now()
        retry = not success and delivery.attempt_count < delivery.max_attempts
        status = "success" if success else "failed"
        next_retry_at = None
        if retry:
            status = "retrying"
            next_retry_at = calculate_next_retry_time(delivery)
        async with get_session_context() as session:
            # An expired worker must not overwrite the new attempt or its stats.
            saved = await session.scalar(
                update(WebhookDelivery)
                .where(
                    WebhookDelivery.id == delivery.id,
                    WebhookDelivery.status == "pending",
                    WebhookDelivery.attempt_count == delivery.attempt_count,
                    WebhookDelivery.next_retry_at == delivery.next_retry_at,
                    WebhookDelivery.next_retry_at > now,
                )
                .values(
                    status=status,
                    status_code=status_code,
                    error_message=error,
                    next_retry_at=next_retry_at,
                    completed_at=None if retry else now,
                )
                .returning(WebhookDelivery.id)
            )
            if saved is None:
                logger.warning("Webhook lease lost", delivery_id=delivery.id)
                return

            stats = update(Webhook).where(Webhook.id == delivery.webhook_id)
            if success:
                await session.execute(stats.values(last_success_at=now, failure_count=0))
            elif not retry:
                await session.execute(
                    stats.values(last_failure_at=now, failure_count=Webhook.failure_count + 1)
                )
            await session.commit()
        if not success:
            logger.warning(
                "Webhook delivery failed",
                delivery_id=delivery.id,
                status=status,
                attempt=delivery.attempt_count,
                next_retry=next_retry_at.isoformat() if next_retry_at else None,
            )

    async def _deliver_webhook(self, delivery_id: str) -> bool:
        """Only the worker that claimed the row may send and commit its result."""
        try:
            claimed = await self._claim(delivery_id)
            if claimed is None:
                return False
            webhook, delivery = claimed
            try:
                async with asyncio.timeout(SEND_TIMEOUT_SECONDS):
                    result = await send_webhook(webhook, delivery)
            except TimeoutError:
                result = False, None, "Webhook delivery timed out"
            await self._finish(delivery, *result)
            return True
        except Exception as e:
            logger.error("Error delivering webhook", delivery_id=delivery_id, error=str(e))
            return False

    async def _retry_worker(self) -> None:
        """Background worker for retrying failed deliveries"""
        logger.info("Webhook retry worker started")

        while self.running:
            try:
                await self.retry_due_deliveries()
                await asyncio.sleep(30)

            except asyncio.CancelledError:
                logger.info("Webhook retry worker cancelled")
                break

            except Exception as e:
                logger.error("Error in webhook retry worker", error=str(e))
                await asyncio.sleep(60)  # Sleep longer on error

        logger.info("Webhook retry worker stopped")

    async def retry_due_deliveries(self) -> int:
        """Attempt queued or interrupted deliveries and retries that are due."""
        async with get_session_context() as session:
            result = await session.scalars(
                select(WebhookDelivery.id)
                .where(_due(utc_now()))
                .order_by(WebhookDelivery.created_at, WebhookDelivery.id)
                .limit(10)
            )
            candidates = result.all()
        # This list is only a hint. The conditional UPDATE decides ownership.
        return sum(await asyncio.gather(*(self._deliver_webhook(key) for key in candidates)))

    def _matches_filters(self, data: dict, filters: dict) -> bool:
        """
        Check if data matches webhook filters

        Args:
            data: Event data
            filters: Webhook filters

        Returns:
            True if matches
        """
        for key, value in filters.items():
            if key not in data or data[key] != value:
                return False
        return True


# Global service instance
_webhook_delivery_service: WebhookDeliveryService | None = None


def get_webhook_delivery_service() -> WebhookDeliveryService:
    """Get webhook delivery service singleton"""
    global _webhook_delivery_service
    if _webhook_delivery_service is None:
        _webhook_delivery_service = WebhookDeliveryService()
    return _webhook_delivery_service
