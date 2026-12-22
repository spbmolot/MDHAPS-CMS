"""Transactional outbox for forms. Claim, send and finish in separate steps."""

import asyncio
from collections import defaultdict
from collections.abc import Iterable
from datetime import datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.datetimes import normalize_datetime_to_utc, utc_now
from app.core.logging import get_logger
from app.db.delivery_models import FormDelivery
from app.db.form_models import Lead
from app.db.session import get_session_context
from app.services import form_channels

logger = get_logger(__name__)
BACKOFF = (30, 120, 600, 3600)
MAX_ATTEMPTS = len(BACKOFF) + 1
LEASE = timedelta(seconds=90)
SEND_TIMEOUT = 30


def configured_channels() -> list[str]:
    return list(form_channels.destinations(get_settings()))


def enqueue(session: AsyncSession, lead_id: str, channels: Iterable[str]) -> None:
    """Stage work in the same transaction as the lead. Delivery starts after commit."""
    routes = form_channels.destinations(get_settings())
    for channel in dict.fromkeys(channels):
        job = FormDelivery(lead_id=lead_id, channel=channel, destination=routes.get(channel, ""))
        if channel not in routes:
            job.status = "failed"
            job.error = "unconfigured"
        session.add(job)


async def deliveries(session: AsyncSession, lead_ids: Iterable[str]) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    rows = await session.execute(
        select(
            FormDelivery.lead_id, FormDelivery.channel, FormDelivery.status, FormDelivery.attempts
        )
        .where(FormDelivery.lead_id.in_(lead_ids))
        .order_by(FormDelivery.channel)
    )
    for key, channel, status, attempts in rows:
        grouped[key].append({"channel": channel, "status": status, "attempts": attempts})
    return dict(grouped)


async def retry(session: AsyncSession, lead_id: str) -> int:
    """A manual retry authorizes use of the current recipient for failed jobs only."""
    count = 0
    for channel, destination in form_channels.destinations(get_settings()).items():
        reset = await session.scalar(
            update(FormDelivery)
            .where(
                FormDelivery.lead_id == lead_id,
                FormDelivery.channel == channel,
                FormDelivery.status == "failed",
                select(Lead.id).where(Lead.id == lead_id, Lead.status != "spam").exists(),
            )
            .values(
                status="pending",
                attempts=0,
                error=None,
                next_attempt_at=utc_now(),
                destination=destination,
            )
            .returning(FormDelivery.id)
        )
        count += int(reset is not None)
    return count


async def cancel(session: AsyncSession, lead_id: str) -> None:
    """Stop pending attempts when staff mark the lead as spam."""
    await session.execute(
        update(FormDelivery)
        .where(FormDelivery.lead_id == lead_id, FormDelivery.status == "pending")
        .values(status="failed", error="spam", next_attempt_at=None)
    )


async def remove(session: AsyncSession, lead_id: str) -> None:
    # SQLite foreign key enforcement is connection-specific.
    await session.execute(delete(FormDelivery).where(FormDelivery.lead_id == lead_id))


def _payload(lead: Lead) -> dict:
    files = {field["key"] for field in lead.fields if field["type"] == "file"}
    return {
        "event": "lead.created",
        "id": lead.id,
        "created_at": normalize_datetime_to_utc(lead.created_at).isoformat(),
        "consent_at": normalize_datetime_to_utc(lead.consent_at).isoformat(),
        "form_id": lead.form_id,
        "form_slug": lead.form_slug,
        "form_version": lead.form_version,
        "locale": lead.locale,
        "values": {k: v for k, v in lead.values.items() if k not in files},
    }


def _due(now: datetime):
    return (FormDelivery.status == "pending") & (FormDelivery.next_attempt_at <= now)


async def _claim(key: str, settings: Settings) -> tuple[FormDelivery, dict] | None:
    now = utc_now()
    async with get_session_context() as session:
        job = await session.scalar(
            update(FormDelivery)
            .where(FormDelivery.id == key, _due(now))
            .values(next_attempt_at=now + LEASE)
            .returning(FormDelivery)
        )
        if job is None:
            return None

        lead = await session.get(Lead, job.lead_id)
        if lead is None or lead.status == "spam":
            job.error = "cancelled"
        elif job.destination != form_channels.destinations(settings).get(job.channel):
            job.error = "destination_changed"
        elif job.attempts >= MAX_ATTEMPTS:
            job.error = "interrupted"
        else:
            job.attempts += 1
            payload = _payload(lead)
            await session.commit()
            return job, payload
        job.status = "failed"
        job.next_attempt_at = None
        await session.commit()
        return None


async def _finish(job: FormDelivery, error: str | None, *, temporary: bool = False) -> None:
    now = utc_now()
    status, next_attempt_at = ("failed" if error else "sent"), None
    if temporary and job.attempts < MAX_ATTEMPTS:
        status = "pending"
        next_attempt_at = now + timedelta(seconds=BACKOFF[job.attempts - 1])
    async with get_session_context() as session:
        # Include the exact lease to avoid overwriting a manual retry, cancellation or takeover.
        await session.execute(
            update(FormDelivery)
            .where(
                FormDelivery.id == job.id,
                FormDelivery.status == "pending",
                FormDelivery.attempts == job.attempts,
                FormDelivery.next_attempt_at == job.next_attempt_at,
                FormDelivery.next_attempt_at > now,
            )
            .values(status=status, next_attempt_at=next_attempt_at, error=error)
        )
        await session.commit()


async def _deliver(key: str, settings: Settings) -> None:
    claimed = await _claim(key, settings)
    if not claimed:
        return
    job, payload = claimed
    try:
        async with asyncio.timeout(SEND_TIMEOUT):
            await form_channels.send(job.channel, payload, settings)
    except form_channels.Rejected:
        await _finish(job, "rejected")
    except Exception:
        # Network/SMTP exceptions may include recipient details, answers or credentials.
        await _finish(job, "unavailable", temporary=True)
    else:
        await _finish(job, None)


async def run_pending(settings: Settings) -> None:
    async with get_session_context() as session:
        keys = list(
            await session.scalars(
                select(FormDelivery.id)
                .where(_due(utc_now()))
                .order_by(FormDelivery.next_attempt_at, FormDelivery.id)
                .limit(4)
            )
        )
    await asyncio.gather(*(_deliver(key, settings) for key in keys))


async def worker(settings: Settings) -> None:
    """A crashed process releases a job when its deadline expires."""
    while True:
        try:
            await run_pending(settings)
        except Exception as exc:
            logger.warning("Form delivery worker unavailable", type=type(exc).__name__)
        await asyncio.sleep(3)
