"""One site-local review for an operator. Only aggregate values leave the service."""
import asyncio
import hashlib
import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from weakref import WeakKeyDictionary

from fastapi import HTTPException
from sqlalchemy import Text, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app import __version__
from app.config import Settings
from app.db.catalog_changes import Watermark, changes_since
from app.db.core_models import Content, Role, User
from app.db.models import (
    AuditLog,
    CatalogChange,
    ContentTranslation,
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
from app.services import fleet, form_channels, wp_reports
from app.services.extension_contract import PLUGIN_API_VERSION, SDK_VERSION
from app.services.themes import check_site, verify_runtime
from app.services.translation_state import shared_schema, translation_cells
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


@dataclass
class CatalogChecks:
    """Discard these per-engine results on every catalog or locale change."""

    page_support: str | None = None
    imports: tuple[str, list[dict]] | None = None


async def receipt_stamp(session: AsyncSession, jobs: list[str]) -> str:
    """Detect receipt repairs made outside the importer without rebuilding the graph."""
    columns = tuple(WordPressRecord.__table__.columns)
    active = WordPressRecord.job_id.in_(jobs)
    if session.get_bind().dialect.name == "postgresql":
        row = cast(func.row(*columns), Text)
        totals = await session.execute(
            select(func.count(), func.sum(func.hashtextextended(row, 0))).where(active)
        )
        return digest(tuple(totals.one()))

    # SQLite has no built-in hash aggregate. Stream the raw projection rather
    # than loading all records as ORM objects or concatenating the whole job.
    data = hashlib.sha256()
    rows = await session.stream_scalars(
        select(func.json_array(*columns))
        .where(active)
        .order_by(WordPressRecord.job_id, WordPressRecord.kind, WordPressRecord.wp_id)
        .execution_options(yield_per=512)
    )
    try:
        async for batch in rows.partitions(512):
            for value in batch:
                data.update(value.encode())
    finally:
        await rows.close()
    return data.hexdigest()


async def migration(session: AsyncSession, cfg: Settings, catalog: CatalogChecks):
    # A newer import of the same source/type supersedes its previous review.
    latest = {}
    for job in await session.scalars(
        select(WordPressJob)
        .where(WordPressJob.status != "cancelled")
        .order_by(WordPressJob.created_at.desc(), WordPressJob.id.desc())
    ):
        latest.setdefault((job.site, job.wp_type), job)
    if not latest:
        catalog.imports = None
        return [result("import", state="na"), result("redirects", state="na")]

    counts = Counter()
    locales = await session.execute(
        select(Locale.code, Locale.is_default)
        .where(Locale.is_active.is_(True))
        .order_by(Locale.code)
    )
    languages = [tuple(row) for row in locales]
    # Import batches advance the job revision in the transaction containing
    # their receipts. Only terminal jobs are immutable between revisions.
    scope = None
    if all(job.status == "completed" for job in latest.values()):
        try:
            theme = wp_reports.get_active_manifest(cfg)
        except HTTPException:
            catalog.imports = None
        else:
            receipts = await receipt_stamp(session, [j.id for j in latest.values()])
            scope = digest(
                theme, languages, receipts, [(j.id, j.revision) for j in latest.values()]
            )
            if catalog.imports is not None and catalog.imports[0] == scope:
                return [item.copy() for item in catalog.imports[1]]
    revisions = []
    for job in latest.values():
        graph = await wp_reports.routes(session, job, launch=cfg)
        revisions.append((job.id, job.revision, graph.snapshot))
        if job.status != "completed":
            counts["import"] += 1
        # The same projection as the importer, with one pass for both reports.
        kinds, redirects = await wp_reports.summary_for_job(session, job, graph)
        for kind, states in kinds.items():
            for state, amount in states.items():
                if kind == "image":
                    counts["import"] += amount if state != "imported" else 0
                elif kind == "link":
                    counts["redirects"] += amount if state not in ("linked", "external") else 0
                elif state not in ("created", "updated", "unchanged"):
                    counts["import"] += amount
        counts["redirects"] += sum(
            n for key, n in redirects.items() if key not in ("linked", "external")
        )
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
    rows = [
        result("import", counts["import"], context=revisions),
        result(
            "redirects",
            counts["redirects"],
            state="blocker" if counts["redirects"] else "manual",
            context=(languages, revisions, scope),
        ),
    ]
    # Store independent copies. Adding a manual decision must never mutate
    # the next operator's report or bypass a fresh audit-log lookup.
    if scope:
        catalog.imports = scope, [item.copy() for item in rows]
    return rows


async def submissions(session: AsyncSession, cfg: Settings):
    # The form revision alone says nothing about server-side recipient changes.
    # Correlated checks use the existing lead and delivery indexes, returning
    # one row per active form without reading submitted values or credentials.
    destinations = form_channels.destinations(cfg)
    # Do not combine receipts from different tests. In particular, moving
    # A -> B -> A must not count an old receipt from A while B received the
    # last submission. An ordinary new submission need not change the scope.
    latest = (
        select(Lead.id)
        .where(Lead.form_id == Form.id, Lead.form_version == Form.version, Lead.status != "spam")
        .order_by(Lead.created_at.desc(), Lead.id.desc())
        .limit(1)
        .correlate(Form)
        .scalar_subquery()
    )
    sent = [
        select(FormDelivery.id)
        .where(
            FormDelivery.lead_id == latest,
            FormDelivery.channel == channel,
            FormDelivery.destination == recipient,
            FormDelivery.status == "sent",
        )
        .exists()
        for channel, recipient in destinations.items()
    ]
    current = await session.execute(
        select(Form.id, Form.version, Form.channels, latest.is_not(None), *sent)
        .where(Form.published.is_(True))
        .order_by(Form.id)
    )
    scope = []
    missing = unverified = 0
    for key, version, channels, received, *receipts in current:
        proof = dict(zip(destinations, receipts, strict=True))
        routes = [(channel, destinations.get(channel)) for channel in sorted(channels)]
        scope.append((key, version, routes))
        missing_channels = sum(not proof.get(channel) for channel in channels)
        unverified += missing_channels
        if not received or missing_channels:
            missing += 1
    outstanding = await session.scalar(
        select(func.count())
        .select_from(FormDelivery)
        .join(Lead, Lead.id == FormDelivery.lead_id)
        .where(Lead.status != "spam", FormDelivery.status.in_(("pending", "failed", "reconcile")))
    )
    if not scope:
        return [
            result("forms", state="na"),
            result("delivery", outstanding, state="blocker" if outstanding else "na"),
        ]
    # A successful dispatch still requires the operator to verify actual receipt.
    return [
        result("forms", missing, state="blocker" if missing else "manual", context=scope),
        result("delivery", outstanding + unverified),
    ]


async def access(session: AsyncSession, cfg: Settings):
    assignments = None
    if cfg.fleet_dir:
        try:
            assignments = await run_in_threadpool(fleet.assignments, cfg.fleet_dir)
        except HTTPException:
            return result("access", 1)
    # Compare effective inputs, not general user.updated_at (profile and login
    # events must not revoke a review). Audit changes also cover A -> B -> A.
    roles = await session.execute(select(Role.id, Role.name, Role.permissions).order_by(Role.id))
    members = await session.execute(select(User.id, User.role_id, User.is_active).order_by(User.id))
    changes = AuditLog.payload["changes"]
    last_change = await session.scalar(
        select(AuditLog.id)
        .where(
            AuditLog.action.in_(
                ("user.create", "user.delete", "role.create", "role.delete", "fleet.access")
            )
            | (
                (AuditLog.action == "user.update")
                & (
                    changes["role_id"].as_string().is_not(None)
                    | changes["is_active"].as_string().is_not(None)
                )
            )
            | ((AuditLog.action == "role.update") & changes["permissions"].as_string().is_not(None))
        )
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(1)
    )
    context = (
        [(key, name, sorted(permissions)) for key, name, permissions in roles],
        [tuple(member) for member in members],
        last_change,
        assignments,
    )
    return result("access", state="manual", context=context)


async def extensions(session, cfg, catalog: CatalogChecks):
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
        key = digest(support.model_dump())
        if catalog.page_support != key:
            try:
                await check_site(session, support)
            except HTTPException:
                blocked += 1
            else:
                catalog.page_support = key
        # The running build can change independently of the database.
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


@dataclass
class TranslationReview:
    # One integer per published source with a problem. Never cache credentials,
    # user permissions, delivery receipts or the operator's decision.
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    watermark: Watermark | None = None
    scope: str = ""
    journal: tuple = ()
    unresolved: dict[str, int] = field(default_factory=dict)
    missing: int = 0
    catalog: CatalogChecks = field(default_factory=CatalogChecks)


_reviews: WeakKeyDictionary = WeakKeyDictionary()
MAX_DELTA = 2000


async def translation_totals(session: AsyncSession, ids: set[str] | None) -> dict[str, int]:
    """Keep the translation centre's exact definition, including metadata-only edits."""
    cells = (await translation_cells(session)).where(
        Content.status == "published", Locale.is_active.is_(True)
    )
    if ids is not None:
        cells = cells.where(Content.id.in_(ids))
    elif session.get_bind().dialect.name == "postgresql":
        # A full join of every source, history document and target language
        # can spill gigabytes of JSON to disk before grouping. Count the easy
        # cases on narrow columns. Only translations tied to a different
        # source version need the exact shared field comparison.
        locales = (
            await session.execute(
                select(Locale.id, Locale.is_default).where(Locale.is_active.is_(True))
            )
        ).all()
        if not locales:
            return {}
        active = [uid for uid, _ in locales]
        default = [uid for uid, primary in locales if primary]
        t = ContentTranslation
        # Non-default languages always need a translation. A default-language
        # cell exists only if a corresponding translation was actually saved.
        expected = len(active) - len(default) + func.count().filter(t.locale_id.in_(default))
        fresh = func.count().filter(
            t.status == "published", t.source_version == Content.version
        )
        base = (
            select(Content.id, (expected - fresh).label("needed"))
            .outerjoin(t, (t.content_id == Content.id) & t.locale_id.in_(active))
            .where(Content.status == "published")
            .group_by(Content.id)
            .subquery()
        )
        older = (
            cells.with_only_columns(Content.id, cells.selected_columns.state)
            .where(t.status == "published", t.source_version != Content.version)
            .cte()
            .prefix_with("MATERIALIZED")
        )
        matching = (
            select(older.c.id, func.count().label("confirmed"))
            .where(older.c.state == "published")
            .group_by(older.c.id)
            .subquery()
        )
        missing = base.c.needed - func.coalesce(matching.c.confirmed, 0)
        query = (
            select(base.c.id, missing)
            .outerjoin(matching, matching.c.id == base.c.id)
            .where(missing > 0)
        )
        return dict((await session.execute(query)).all())
    query = (
        cells.with_only_columns(Content.id, func.count())
        .where(cells.selected_columns.state != "published")
        .group_by(Content.id)
    )
    return dict((await session.execute(query)).all())


async def translations(session: AsyncSession) -> tuple[dict, CatalogChecks]:
    review = _reviews.setdefault(session.get_bind(), TranslationReview())
    async with review.lock:
        locales = await session.execute(
            select(Locale.id, Locale.code, Locale.is_default)
            .where(Locale.is_active.is_(True))
            .order_by(Locale.code)
        )
        scope = digest([tuple(row) for row in locales], await shared_schema(session))
        previous = review.watermark if scope == review.scope else None
        mark, dirty = await changes_since(session, previous, limit=MAX_DELTA + 1)
        if not previous or mark.high < previous.high or len(dirty) > MAX_DELTA:
            previous = None
        if not previous or dirty:
            # Capture the review basis before scanning. Later commits remain
            # visible to the next check, including out-of-order PostgreSQL writers.
            revision = CatalogChange.revision
            stamp = func.max(revision)
            if session.get_bind().dialect.name == "postgresql":
                stamp = func.sum(
                    func.hashtextextended(func.concat_ws("/", CatalogChange.content_id, revision), 0)
                )
            journal = tuple(
                (await session.execute(select(stamp, func.count(CatalogChange.content_id)))).one()
            )
            updated = await translation_totals(session, dirty if previous else None)
            if previous:
                for uid in dirty:
                    review.missing -= review.unresolved.pop(uid, 0)
                review.unresolved.update(updated)
            else:
                review.unresolved = updated
                review.missing = 0
            review.missing += sum(updated.values())
            review.scope = scope
            review.journal = journal
            review.catalog = CatalogChecks()
        review.watermark = mark
        item = result(
            "translations",
            review.missing,
            state="warning" if review.missing else "ok",
            context=(scope, review.journal),
        )
        return item, review.catalog


async def checks(session: AsyncSession, cfg: Settings):
    translation, catalog = await translations(session)
    rows = await migration(session, cfg, catalog)
    count = await session.scalar(select(func.count(Content.id)).where(Content.status == "published"))
    rows.append(result("published", count, state="ok" if count else "blocker"))
    rows.append(translation)
    rows.extend(await submissions(session, cfg))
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
    rows.extend(await extensions(session, cfg, catalog))
    rows.append(result("queue", await session.scalar(select(func.count(SyncJob.id)))))
    rows.extend(
        [
            await access(session, cfg),
            result("restore", state="manual"),
            result("capacity", state="manual"),
        ]
    )
    return rows


def apply_decision(item: dict, last: AuditLog | None) -> None:
    # Keep revocation tied to the same evidence. A newer decision supersedes
    # earlier ones even if a previous state later reappears.
    raw = {"accepted": "warning", "verified": "manual"}.get(item["state"], item["state"])
    snapshot = item.get("_basis", item["snapshot"])
    item.update(_basis=snapshot, state=raw, snapshot=digest(snapshot, last.id if last else None))
    item.pop("decided_at", None)
    if last and last.payload and last.payload.get("snapshot") == snapshot:
        expected = "accepted" if raw == "warning" else "verified"
        if last.payload.get("decision") == expected:
            item.update(state=expected, decided_at=last.created_at)


def ready(items: list[dict]) -> bool:
    return not any(item["state"] in ("blocker", "warning", "manual") for item in items)


async def report(session: AsyncSession, cfg: Settings, *, owner: bool):
    items = await checks(session, cfg)
    eligible = {x["code"]: x for x in items if x["state"] in ("manual", "warning")}
    ranked = (
        select(
            AuditLog.id,
            func.row_number()
            .over(
                partition_by=AuditLog.entity_id,
                order_by=(AuditLog.created_at.desc(), AuditLog.id.desc()),
            )
            .label("position"),
        )
        .where(
            AuditLog.action == ACTION,
            AuditLog.entity_type == "launch",
            AuditLog.entity_id.in_(eligible.keys()),
        )
        .subquery()
    )
    logs = await session.scalars(
        select(AuditLog).join(ranked, ranked.c.id == AuditLog.id).where(ranked.c.position == 1)
    )
    latest = {row.entity_id: row for row in logs}
    for code, item in eligible.items():
        apply_decision(item, latest.get(code))

    return {
        "version": __version__,
        "checked_at": datetime.now(UTC),
        "can_decide": owner,
        "items": items,
        "ready": ready(items),
    }
