"""Transactional outbox for forms. Claim, send and finish in separate steps."""

import asyncio
from collections import defaultdict
from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any, Literal

from sqlalchemy import ColumnElement, case, delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, crm_field_keys, get_settings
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
OFFER_KEYS = (
    "content_id",
    "slug",
    "title",
    "duration",
    "version",
    "translation_version",
    "minimum_weeks",
)
MANUAL_RETRY = "manual_retry"
IN_FLIGHT = "awaiting_confirmation"


def configured_channels() -> list[str]:
    return list(form_channels.destinations(get_settings()))


def enqueue(session: AsyncSession, lead_id: str, channels: Iterable[str]) -> None:
    """Stage work in the same transaction as the lead. Delivery starts after commit."""
    settings = get_settings()
    routes = form_channels.destinations(settings)
    for channel in dict.fromkeys(channels):
        job = FormDelivery(lead_id=lead_id, channel=channel, destination=routes.get(channel, ""))
        if channel not in routes:
            if channel == "crm":
                job.destination = form_channels.crm_destination(settings, unconfigured=True)
            job.status = "failed"
            job.error = "unconfigured"
        session.add(job)


async def deliveries(
    session: AsyncSession, lead_ids: Iterable[str]
) -> dict[str, list[dict[str, str | int]]]:
    grouped: dict[str, list[dict[str, str | int]]] = defaultdict(list)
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


def _not_spam(lead_id: str) -> ColumnElement[bool]:
    return select(Lead.id).where(Lead.id == lead_id, Lead.status != "spam").exists()


async def retry(session: AsyncSession, lead_id: str) -> int:
    """Retry confirmed failures. Uncertain CRM outcomes require a separate decision."""
    settings = get_settings()
    count = 0
    for channel, destination in form_channels.destinations(settings).items():
        eligible = [
            FormDelivery.lead_id == lead_id,
            FormDelivery.channel == channel,
            FormDelivery.status == "failed",
            _not_spam(lead_id),
        ]
        if channel == "crm":
            # Unsent v1 jobs historically allow an explicit recipient change. Never widen
            # a v2 snapshot, downgrade it to v1, or redirect an already attempted request.
            unconfigured = form_channels.crm_destination(settings, unconfigured=True)
            unsent = (FormDelivery.attempts == 0) & FormDelivery.destination.in_(["", unconfigured])
            legacy = form_channels.legacy_crm_destination(settings)
            if legacy:
                # Pre-upgrade failures had no record of idempotency support. Surface
                # them for review instead of silently re-sending or stranding the job.
                await session.execute(
                    update(FormDelivery)
                    .where(*eligible, FormDelivery.destination == legacy, FormDelivery.attempts > 0)
                    .values(status="reconcile", error="interrupted", next_attempt_at=None)
                )
                unsent |= (FormDelivery.attempts == 0) & ~FormDelivery.destination.startswith("v2:")
            eligible.append((FormDelivery.destination == destination) | unsent)
        reset = await session.scalar(
            update(FormDelivery)
            .where(*eligible)
            .values(
                status="pending",
                attempts=FormDelivery.attempts if channel == "crm" else 0,
                error=MANUAL_RETRY if channel == "crm" else None,
                next_attempt_at=utc_now(),
                destination=destination,
            )
            .returning(FormDelivery.id)
        )
        count += int(reset is not None)
    return count


async def reconcile(
    session: AsyncSession,
    lead_id: str,
    decision: Literal["received", "resend"],
    attempts: int,
) -> bool:
    """Resolve exactly the uncertain attempt the operator checked with the CRM."""
    if decision not in ("received", "resend") or attempts < 1:
        return False
    statement = update(FormDelivery).where(
        FormDelivery.lead_id == lead_id,
        FormDelivery.channel == "crm",
        FormDelivery.status == "reconcile",
        FormDelivery.attempts == attempts,
        _not_spam(lead_id),
    )
    if decision == "resend":
        settings = get_settings()
        destination = form_channels.destinations(settings).get("crm")
        if not destination:
            return False
        # Retain the attempt count across manual confirmations. A stale button must
        # never acknowledge or authorize a later submission to the same receiver.
        allowed = [destination]
        if legacy := form_channels.legacy_crm_destination(settings):
            allowed.append(legacy)
        statement = statement.where(FormDelivery.destination.in_(allowed)).values(
            status="pending", next_attempt_at=utc_now(), error=MANUAL_RETRY, destination=destination
        )
    else:
        statement = statement.values(status="sent", next_attempt_at=None, error=None)
    return await session.scalar(statement.returning(FormDelivery.id)) is not None


async def cancel(session: AsyncSession, lead_id: str) -> None:
    """Stop pending attempts when staff mark the lead as spam."""
    await session.execute(
        update(FormDelivery)
        .where(FormDelivery.lead_id == lead_id, FormDelivery.status == "pending")
        .values(
            status=case((FormDelivery.error == IN_FLIGHT, "reconcile"), else_="failed"),
            error="spam",
            next_attempt_at=None,
        )
    )


async def remove(session: AsyncSession, lead_id: str) -> None:
    # SQLite foreign key enforcement is connection-specific.
    await session.execute(delete(FormDelivery).where(FormDelivery.lead_id == lead_id))


def _payload(lead: Lead, settings: Settings | None = None) -> dict[str, Any]:
    # Lead.fields and Lead.values are the immutable submission snapshot. Neither the
    # live catalogue nor later status changes, operator notes and attachments belong here.
    files = {field["key"] for field in lead.fields if field["type"] == "file"}
    created_at = normalize_datetime_to_utc(lead.created_at)
    consent_at = normalize_datetime_to_utc(lead.consent_at)
    if created_at is None or consent_at is None:
        raise ValueError("Missing lead timestamp")
    payload = {
        "event": "lead.created",
        "id": lead.id,
        "created_at": created_at.isoformat(),
        "consent_at": consent_at.isoformat(),
        "form_id": lead.form_id,
        "form_slug": lead.form_slug,
        "form_version": lead.form_version,
        "locale": lead.locale,
        "values": {k: v for k, v in lead.values.items() if k not in files},
    }
    if settings is None or settings.form_crm_event_version == "v1":
        return payload
    allowed = set(crm_field_keys(settings.form_crm_fields))
    values = {}
    offers = {}
    for field in lead.fields:
        key = field["key"]
        if key not in allowed or key in files or key not in lead.values:
            continue
        values[key] = lead.values[key]
        offer = field.get("offer")
        if field["type"] in ("service", "specialist") and isinstance(offer, dict):
            # Never include signed tokens, prior offers, unrelated choices or full fields.
            offers[key] = {
                name: offer[name]
                for name in OFFER_KEYS
                if name in offer and (offer[name] is None or type(offer[name]) in (int, str))
            }
    return {**payload, "version": 2, "values": values, "offers": offers}


def _due(now: datetime) -> ColumnElement[bool]:
    return (FormDelivery.status == "pending") & (FormDelivery.next_attempt_at <= now)


async def _claim(key: str, settings: Settings) -> tuple[FormDelivery, dict[str, Any]] | None:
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
        destination = form_channels.destinations(settings).get(job.channel)
        crm = job.channel == "crm"
        unverified = crm and not settings.form_crm_idempotent
        authorized = crm and job.error == MANUAL_RETRY
        if (
            crm
            and destination
            and job.destination == form_channels.legacy_crm_destination(settings)
        ):
            # Never repeat a pre-upgrade attempt without consulting the original recipient.
            job.destination = destination
            unverified = unverified or bool(job.attempts)
        job.status = "failed"
        if lead is None or lead.status == "spam":
            job.error = "cancelled"
        elif job.destination != destination:
            job.error = "destination_changed"
            if crm and job.attempts:
                job.status = "reconcile"
        elif (unverified or job.error == IN_FLIGHT) and job.attempts and not authorized:
            # A process can die after the CRM committed the lead and before we received
            # or saved its reply. Expiring a lease does not prove the request failed.
            job.status = "reconcile"
            job.error = "interrupted"
        elif job.attempts and job.attempts % MAX_ATTEMPTS == 0 and not authorized:
            job.error = "interrupted"
        else:
            job.status = "pending"
            job.attempts += 1
            job.error = IN_FLIGHT if unverified else None
            payload = _payload(lead, settings if crm else None)
            await session.commit()
            return job, payload
        job.next_attempt_at = None
        await session.commit()
        return None


async def _finish(job: FormDelivery, error: str | None, *, temporary: bool = False) -> None:
    now = utc_now()
    status, next_attempt_at = ("failed" if error else "sent"), None
    if temporary and job.error == IN_FLIGHT:
        status = "reconcile"
    elif temporary and job.attempts % MAX_ATTEMPTS:
        # Keep the CRM counter monotonic across retry cycles. An old reconciliation
        # request cannot then match the first attempt in a subsequent cycle.
        status = "pending"
        next_attempt_at = now + timedelta(seconds=BACKOFF[(job.attempts - 1) % MAX_ATTEMPTS])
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
    # Use the same destination and contract from claim through transmission.
    settings = settings.model_copy(deep=True)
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
