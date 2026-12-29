"""One site-local review for an operator. Only aggregate values leave the service."""
import hashlib
import json
from collections import Counter
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import __version__
from app.config import Settings
from app.db.core_models import Content
from app.db.models import (
    AuditLog,
    CatalogChange,
    EditorialPolicy,
    EditorialRevision,
    Form,
    FormDelivery,
    Lead,
    Locale,
    SyncJob,
    WordPressJob,
    WordPressRecord,
)
from app.services import wp_reports
from app.services.extension_contract import PLUGIN_API_VERSION, SDK_VERSION
from app.services.themes import check_site, verify_runtime
from app.services.translation_state import translation_cells
from scripts.upgrade_inventory import inspect_extensions

ACTION = "launch.review"


def digest(*values) -> str:
    data = json.dumps(values, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def result(code, count=0, *, state=None, context=None):
    status = state or ("blocker" if count else "ok")
    return {
        "code": code,
        "count": count,
        "state": status,
        "snapshot": digest(__version__, code, status, count, context),
    }


async def migration(session: AsyncSession):
    # A newer import of the same source/type supersedes its previous review.
    latest = {}
    for job in await session.scalars(
        select(WordPressJob)
        .where(WordPressJob.status != "cancelled")
        .order_by(WordPressJob.created_at.desc(), WordPressJob.id.desc())
    ):
        latest.setdefault((job.site, job.wp_type), job)
    if not latest:
        return [result("import", state="na"), result("redirects", state="na")]

    counts = Counter()
    revisions = []
    for job in latest.values():
        revisions.append((job.id, job.revision))
        if job.status != "completed":
            counts["import"] += 1
        # Reuse the importer's treatment of aliases, media and internal links.
        async for entry in wp_reports.entries(session, job, "all"):
            state = entry["state"]
            if entry["kind"] == "image":
                counts["import"] += state != "imported"
            elif entry["kind"] == "link":
                counts["redirects"] += state not in ("linked", "external")
            else:
                counts["import"] += state not in ("created", "updated", "unchanged")
        counts["import"] += await session.scalar(
            select(func.count())
            .select_from(WordPressRecord)
            .outerjoin(Content, WordPressRecord.content_id == Content.id)
            .where(
                WordPressRecord.job_id == job.id,
                WordPressRecord.state.in_(("created", "updated", "unchanged")),
                Content.id.is_(None),
            )
        )
        async for entry in wp_reports.entries(session, job, "all", redirects=True):
            counts["redirects"] += entry["state"] not in ("linked", "external")
    return [
        result("import", counts["import"], context=revisions),
        result(
            "redirects",
            counts["redirects"],
            state="blocker" if counts["redirects"] else "manual",
            context=revisions,
        ),
    ]


async def submissions(session: AsyncSession):
    current = (
        await session.execute(
            select(Form.id, Form.version).where(Form.published.is_(True)).order_by(Form.id)
        )
    ).all()
    received = (
        select(Lead.id)
        .where(Lead.form_id == Form.id, Lead.form_version == Form.version, Lead.status != "spam")
        .exists()
    )
    missing = await session.scalar(
        select(func.count()).select_from(Form).where(Form.published.is_(True), ~received)
    )
    outstanding = await session.scalar(
        select(func.count())
        .select_from(FormDelivery)
        .join(Lead, Lead.id == FormDelivery.lead_id)
        .where(Lead.status != "spam", FormDelivery.status.in_(("pending", "failed", "reconcile")))
    )
    if not current:
        return [
            result("forms", state="na"),
            result("delivery", outstanding, state="blocker" if outstanding else "na"),
        ]
    # Existing leads prove intake, not that an intended recipient saw a test.
    return [
        result(
            "forms",
            missing,
            state="blocker" if missing else "manual",
            context=[tuple(row) for row in current],
        ),
        result("delivery", outstanding),
    ]


async def extensions(session, cfg):
    inventory = {
        "target": {
            "cms": __version__,
            "api": cfg.api_version,
            "sdk": SDK_VERSION,
            "pluginApi": PLUGIN_API_VERSION,
        },
        "blockers": [],
        "warnings": [],
        "unknowns": [],
    }
    support, enabled = await inspect_extensions(
        await session.connection(), cfg, {"plugins", "locales"}, inventory
    )
    blocked = len(inventory["blockers"]) + len(inventory["unknowns"])
    runtime = "manual"
    if support:
        try:
            await check_site(session, support)
        except HTTPException:
            blocked += 1
        if cfg.theme_runtime_url or cfg.theme_revalidate_url:
            try:
                await verify_runtime(cfg, support)
                runtime = "ok"
            except HTTPException:
                runtime = "blocker"
    else:
        runtime = "blocker"
    if enabled and not cfg.plugin_host_url:
        blocked += 1
    context = digest(inventory)
    warnings = len(inventory["warnings"])
    return [
        result("extensions", blocked, context=context),
        result("advisories", warnings, state="warning" if warnings else "ok", context=context),
        result(
            "runtime",
            state=runtime,
            context=context,
        ),
    ]


async def checks(session: AsyncSession, cfg: Settings):
    rows = await migration(session)
    active = Content.status == "published"
    count = await session.scalar(select(func.count(Content.id)).where(active))
    rows.append(result("published", count, state="ok" if count else "blocker"))
    # The same comparison as the translation centre, including metadata-only revisions.
    cells = (await translation_cells(session)).where(active, Locale.is_active.is_(True)).subquery()
    by_state = dict(
        (await session.execute(select(cells.c.state, func.count()).group_by(cells.c.state))).all()
    )
    missing = sum(n for key, n in by_state.items() if key != "published")
    journal = (
        await session.execute(
            select(func.max(CatalogChange.revision), func.count(CatalogChange.content_id))
        )
    ).one()
    rows.append(
        result(
            "translations",
            missing,
            state="warning" if missing else "ok",
            context=(by_state, tuple(journal)),
        )
    )
    rows.extend(await submissions(session))
    policy = await session.get(EditorialPolicy, 1)
    review = await session.scalar(
        select(func.count(EditorialRevision.id)).where(
            EditorialRevision.state.in_(("review", "changes"))
        )
    )
    rows.append(
        result(
            "editorial",
            review,
            state="warning" if review else "ok",
            context=await session.scalar(select(func.max(EditorialRevision.created_at))),
        )
    )
    rows.append(
        result(
            "approval",
            state="ok" if policy and policy.enabled else "warning",
            context=policy.version if policy else None,
        )
    )
    rows.extend(await extensions(session, cfg))
    rows.append(result("queue", await session.scalar(select(func.count(SyncJob.id)))))
    rows.extend(
        [
            result("access", state="manual"),
            result("restore", state="manual"),
            result("capacity", state="manual"),
        ]
    )
    return rows


async def report(session: AsyncSession, cfg: Settings, *, owner: bool):
    items = await checks(session, cfg)
    # Each log entry supersedes earlier decisions even if an old state reappears.
    for item in items:
        raw = item["state"]
        if raw not in ("manual", "warning"):
            continue
        last = await session.scalar(
            select(AuditLog)
            .where(
                AuditLog.action == ACTION,
                AuditLog.entity_type == "launch",
                AuditLog.entity_id == item["code"],
            )
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(1)
        )
        snapshot = item["snapshot"]
        item["snapshot"] = digest(snapshot, last.id if last else None)
        if last and last.payload and last.payload.get("snapshot") == snapshot:
            expected = "accepted" if raw == "warning" else "verified"
            if last.payload.get("decision") == expected:
                item["state"] = expected
                item["decided_at"] = last.created_at
        # Private digest retained for recording decisions, removed by the HTTP layer.
        item["_basis"] = snapshot

    states = Counter(row["state"] for row in items)
    return {
        "version": __version__,
        "checked_at": datetime.now(UTC),
        "can_decide": owner,
        "items": items,
        "ready": not any(states[k] for k in ("blocker", "warning", "manual")),
    }
