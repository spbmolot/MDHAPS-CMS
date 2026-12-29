"""Read-only editorial checks, with identical link resolution for the impact map."""
import asyncio
import hashlib
import logging
from dataclasses import dataclass
from typing import Annotated, Literal
from urllib.parse import urlsplit
from weakref import WeakKeyDictionary

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy import String, cast, func, select
from sqlalchemy import text as sql
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import editorial
from app.api.admin import load_site_settings
from app.api.content_types import overlay
from app.config import get_settings
from app.db.catalog_changes import Watermark, changes_since
from app.db.core_models import Content, Media
from app.db.form_models import Form
from app.db.models.content_type import ContentType
from app.db.models.editorial import EditorialRevision
from app.db.models.translation import ContentTranslation, Locale
from app.db.session import get_session, get_session_context
from app.security.auth import TokenData, require_human_user, require_permission
from app.services.audit_report import Inputs, Report, affected, finish
from app.services.content_types import ensure_content_types_initialized, row_to_dict
from app.services.deletion_impact import deletion_impact
from app.services.editor_search import title_match
from app.services.plugins import active_plugins
from app.services.site_audit import Audit, Catalog, text
from app.services.themes import load_theme_settings
from app.services.translation_state import translation_cells

router = APIRouter(
    dependencies=[
        Depends(require_human_user),
        Depends(require_permission("content:read")),
        Depends(require_permission("versions:read")),
        Depends(require_permission("translations:read")),
    ]
)
Session = Annotated[AsyncSession, Depends(get_session)]
Reader = Annotated[TokenData, Depends(require_human_user)]


@dataclass
class Cache:
    task: asyncio.Task | None = None
    report: Report | None = None
    mode: str = "full"
    processed: int = 0
    total: int = 0
    failed: bool = False

    def status(self):
        report = self.report
        return {
            "state": "running" if self.task else "failed" if self.failed else "ready",
            "mode": self.mode,
            "processed": self.processed,
            "total": self.total,
            "generation": report.generation if report else None,
            "updated_at": report.updated_at if report else None,
        }


_caches: WeakKeyDictionary = WeakKeyDictionary()
logger = logging.getLogger(__name__)
MAX_INCREMENT = 10_000


async def inputs(session: AsyncSession) -> Inputs:
    settings = get_settings()
    await ensure_content_types_initialized(session, settings)
    types = await session.scalars(select(ContentType))
    schema = overlay({r.name: row_to_dict(r) for r in types}, await active_plugins(session))
    try:
        domain = urlsplit(load_site_settings(settings).siteUrl).netloc.lower()
    except (ValueError, OSError):
        domain = ""
    locales = list(
        (
            await session.execute(
                select(Locale.id, Locale.code, Locale.is_default)
                .where(Locale.is_active)
                .order_by(Locale.code)
            )
        ).tuples()
    )
    postgres = session.get_bind().dialect.name == "postgresql"

    def stamp(*columns):
        if postgres:
            # Commutative across workers and plans. Return a single numeric
            # value, not N records, to the API process.
            return func.sum(func.hashtextextended(func.concat_ws("\x1f", *columns), 0))
        return func.group_concat(func.json_array(*columns))

    fields = (
        (Form.id, Form.slug, Form.published),
        (Media.url, cast(Media.variants, String)),
    )
    signatures = (
        await session.execute(select(*(select(stamp(*cols)).scalar_subquery() for cols in fields)))
    ).one()
    values = (
        tuple(signatures)
        if postgres
        else tuple(hashlib.blake2b((s or "").encode(), digest_size=16).digest() for s in signatures)
    )
    return Inputs(
        domain, load_theme_settings(settings)["active"] == "studio", schema, locales, values
    )


async def entries(session: AsyncSession, ids: set[str] | None = None) -> dict:
    statement = select(
        Content.id,
        Content.content_type_id,
        Content.slug,
        Content.status,
        Content.fields["title"].as_string().label("title"),
    )
    if ids is not None:
        statement = statement.where(Content.id.in_(ids))
    result = {}
    stream = await session.stream(statement.execution_options(yield_per=1024))
    try:
        async for rows in stream.partitions(1024):
            result.update(
                {
                    (r.content_type_id, r.slug): {
                        "id": r.id,
                        "type": r.content_type_id,
                        "slug": r.slug,
                        "status": r.status,
                        "title": text(r.title, r.slug)[:240],
                    }
                    for r in rows
                }
            )
    finally:
        await stream.close()
    return result


async def scan(
    session: AsyncSession,
    source: Inputs,
    previous: Report | None,
    dirty: set[str],
    watermark: Watermark,
    cache: Cache,
) -> Report:
    """Parse only edited sources and pages affected by address/visibility changes."""
    if previous is not None:
        changed = await entries(session, dirty)
        ids = await asyncio.to_thread(affected, previous, dirty, changed)
        # A single renamed target can have more backlinks than the database
        # supports bind parameters. Keep every incremental query bounded.
        if len(ids) > MAX_INCREMENT:
            cache.mode = "full"
            return await scan(session, source, None, set(), watermark, cache)
        items = previous.audit.catalog.entries.copy()
        for uid in dirty:
            if key := previous.by_id.get(uid):
                items.pop(key)
        items.update(changed)
        cache.total = len(ids)
        by_id = {uid: previous.by_id[uid] for uid in ids - dirty}
        by_id.update((r["id"], key) for key, r in changed.items())
    else:
        items = await entries(session)
        ids = set()
        cache.total = len(items)
        by_id = {r["id"]: key for key, r in items.items()}
    # An incremental run already checked the signatures in this transaction.
    # Reuse both immutable indexes instead of fetching the media library again.
    if previous is not None:
        forms = previous.audit.catalog.forms
        media = previous.audit.catalog.media
    else:
        forms = set(await session.scalars(select(Form.slug).where(Form.published)))
        media = set()
        stream = await session.stream(
            select(Media.url, Media.variants).execution_options(yield_per=1024)
        )
        try:
            async for url, variants in stream:
                for link in [url, *(v.get("url") for v in variants or [] if isinstance(v, dict))]:
                    if isinstance(link, str) and link.startswith("/uploads/"):
                        media.add(link)
        finally:
            await stream.close()
    catalog = Catalog(
        studio=source.studio,
        site=source.domain,
        languages={code for _, code, _ in source.locales},
        entries=items,
        forms=forms,
        media=media,
    )

    audit = Audit(catalog)
    schema = source.schema
    # Only heading checks need fallback fields. Keep just the relevant titles
    # during this scan rather than copying the source article per language.
    originals = {}

    def read_sources(batch):
        for content_id, fields, meta in batch:
            key = by_id.get(content_id)
            if not key:
                continue
            audit.visit(key, fields, schema.get(key[0], {}).get("fields", []), meta)
            original = {"title": fields.get("title")}
            blocks = fields.get("blocks")
            if isinstance(blocks, list):
                original["blocks"] = [
                    {"type": block.get("type"), "title": block.get("title")}
                    if isinstance(block, dict)
                    else {}
                    for block in blocks
                ]
            originals[content_id] = original

    def read_translations(batch):
        for r in batch:
            key = by_id.get(r.content_id)
            if not key:
                continue
            if r.state != "published":
                audit.issue(key, "languages", r.state, r.code)
            if r.fields is not None:
                audit.visit(
                    key,
                    r.fields,
                    schema.get(key[0], {}).get("fields", []),
                    r.meta,
                    r.code,
                    base=originals.get(r.content_id),
                    checks=r.translation_status == "published",
                )

    # Use one streaming plan per table. Repeating a large join for every
    # 256 ids can force hundreds of full scans on PostgreSQL.
    base = select(Content.id, Content.fields, Content.meta)
    translations = (await translation_cells(session)).add_columns(
        ContentTranslation.fields, ContentTranslation.meta
    )
    if previous:
        base = base.where(Content.id.in_(ids))
        translations = translations.where(Content.id.in_(ids))
    done = 0
    for query, consume in ((base, read_sources), (translations, read_translations)):
        cursor = await session.stream(query.execution_options(yield_per=256))
        try:
            async for batch in cursor.partitions(256):
                await asyncio.to_thread(consume, batch)
                done += len(batch)
                cache.processed = min(cache.total, done // (1 + len(source.locales)))
        finally:
            await cursor.close()
    originals.clear()
    cache.processed = cache.total
    return await asyncio.to_thread(finish, source, audit, watermark, previous, ids, by_id)


async def _rebuild(engine, cache: Cache, refresh: bool):
    previous = cache.report
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            if engine.dialect.name == "postgresql":
                await session.execute(sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
            else:
                await session.execute(sql("BEGIN"))
            current = await inputs(session)
            if refresh or previous is None or current != previous.inputs:
                previous = None
            watermark, ids = await changes_since(
                session, previous.watermark if previous else None, limit=MAX_INCREMENT + 1
            )
            if len(ids) > MAX_INCREMENT or (previous and watermark.high < previous.watermark.high):
                previous = None
            cache.mode = "incremental" if previous else "full"
            if previous and not ids:
                return
            built = await scan(session, current, previous, ids, watermark, cache)
        # Publish only complete snapshots. Changes committed during this run
        # remain in the journal and are picked up on the next check.
        cache.report = built
    except Exception:
        cache.failed = True
        logger.exception("Background site audit failed")
    finally:
        cache.task = None


async def request_report(session: AsyncSession, refresh: bool = False) -> Cache:
    """Start at most one independent worker and never wait with a DB connection."""
    engine = session.bind
    cache = _caches.setdefault(session.get_bind(), Cache())
    if cache.task or (cache.failed and not refresh):
        return cache
    previous = cache.report
    full = refresh or previous is None
    ids: set[str] = set()
    if full:
        # Keep the one-time schema seed out of the read-only worker transaction.
        # The worker itself takes the first expensive media/form fingerprint.
        await ensure_content_types_initialized(session, get_settings())
    elif previous is not None:
        full = await inputs(session) != previous.inputs
        if not full:
            watermark, ids = await changes_since(
                session, previous.watermark, limit=MAX_INCREMENT + 1
            )
            if not ids and watermark.high >= previous.watermark.high:
                return cache
            full = len(ids) > MAX_INCREMENT or watermark.high < previous.watermark.high
    # There is no await between the final generation check and task assignment.
    if cache.task is None and cache.report is previous:
        cache.failed = False
        cache.mode = "full" if full else "incremental"
        cache.processed = 0
        cache.total = 0 if full else len(ids)
        cache.task = asyncio.create_task(_rebuild(engine, cache, full), name="site-audit")
    return cache


async def report_for(session: AsyncSession, refresh: bool, background: bool):
    cache = await request_report(session, refresh)
    if background:
        return cache
    # An existing scan can predate this request. Catch up once after joining
    # it, so an edit already committed at request time is included as well.
    for attempt in range(2):
        task = cache.task  # Completion can clear cache.task during commit.
        if task is None:
            break
        await session.commit()
        await asyncio.shield(task)
        if not attempt and not cache.failed:
            cache = await request_report(session)
    if cache.failed:
        raise HTTPException(503, "Site audit failed. Retry with refresh=true.")
    return cache


async def watch_reports():
    """Keep requested reports current even after the editor leaves the page."""
    while True:
        await asyncio.sleep(5)
        try:
            async with get_session_context() as session:
                cache = _caches.get(session.get_bind())
                if cache and cache.report and not cache.task and not cache.failed:
                    await request_report(session)
        except Exception:
            logger.exception("Unable to check pending site audit changes")


async def stop_reports():
    tasks = [c.task for c in list(_caches.values()) if c.task]
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


@router.get("/status")
async def status(session: Session) -> dict:
    cache = await request_report(session)
    return {"audit_status": cache.status()}


async def working_copies(session: AsyncSession, user: TokenData, report: Report) -> Audit:
    """Re-evaluate visibility on every request without mutating the shared graph."""
    audit = Audit(report.audit.catalog)
    items = audit.catalog.entries
    schema = report.inputs.schema
    work = (
        select(EditorialRevision, Content)
        .join(Content, Content.id == EditorialRevision.content_id)
        .where(EditorialRevision.state.not_in(editorial.CLOSED))
    )
    if not user.can("content:publish"):
        work = work.where(
            (EditorialRevision.author == user.user_id)
            | (EditorialRevision.assignee == user.user_id)
        )
    async for revision, item in await session.stream(work.execution_options(yield_per=50)):
        key = (item.content_type_id, item.slug)
        if items.get(key, {}).get("id") != item.id or not editorial.can_open(user, item):
            continue
        specs = schema.get(key[0], {}).get("fields", [])
        audit.visit(key, revision.data["fields"], specs, revision=True, checks=False)
        for locale, translation in (revision.data.get("translations") or {}).items():
            audit.visit(
                key,
                translation.get("fields") or {},
                specs,
                locale=locale,
                revision=True,
                checks=False,
            )
    return audit


@router.get("")
async def audit_site(
    session: Session,
    group: Literal["links", "metadata", "headings", "languages"] | None = None,
    q: str = Query("", max_length=200),
    locale: str | None = Query(None, max_length=10),
    published: bool = False,
    page: int = Query(1, ge=1, le=10000000),
    refresh: bool = False,
    background: bool = False,
) -> dict:
    cache = await report_for(session, refresh, background)
    report = cache.report
    if not report:
        return JSONResponse({"audit_status": cache.status()}, status_code=202)
    status_info = cache.status()
    result = await asyncio.to_thread(
        report.select, group, q.strip().casefold(), locale, published, page
    )
    if background:
        result["audit_status"] = status_info
    return result


@router.get("/catalog")
async def choose_content(
    session: Session,
    q: str = Query("", max_length=200),
    page: int = Query(1, ge=1, le=10000000),
) -> dict:
    query = select(Content)
    title = Content.fields["title"].as_string()
    if q.strip():
        query = query.where(
            await title_match(session, q.strip(), title, Content.slug, Content.content_type_id)
        )
    total = await session.scalar(select(func.count()).select_from(query.subquery()))
    fields = query.with_only_columns(
        Content.id, Content.content_type_id, Content.slug, Content.status, title.label("title")
    )
    rows = await session.execute(
        fields.order_by(Content.content_type_id, Content.slug).limit(60).offset((page - 1) * 60)
    )
    return {
        "total": total,
        "items": [
            {
                "id": r.id,
                "type": r.content_type_id,
                "slug": r.slug,
                "status": r.status,
                "title": text(r.title, r.slug)[:240],
            }
            for r in rows
        ],
    }


@router.get("/impact/{content_id}")
async def impact(
    content_id: str,
    session: Session,
    user: Reader,
    limit: int | None = Query(None, ge=1, le=100),
    forms_page: int = Query(1, ge=1, le=10000000),
    incoming_page: int = Query(1, ge=1, le=10000000),
    outgoing_page: int = Query(1, ge=1, le=10000000),
    refresh: bool = False,
    background: bool = False,
) -> dict:
    cache = await report_for(session, refresh, background)
    report = cache.report
    if report is None or (content_id not in report.by_id and (cache.task or cache.failed)):
        return JSONResponse({"audit_status": cache.status()}, status_code=202)
    status_info = cache.status()
    key = report.by_id.get(content_id)
    if not key:
        raise HTTPException(404, "Content not found")
    private = await working_copies(session, user, report)
    result = await asyncio.to_thread(
        report.audit.impact,
        key,
        private,
        limit=limit,
        incoming_page=incoming_page,
        outgoing_page=outgoing_page,
    )
    result["deletion"] = await deletion_impact(session, content_id, key[0], forms_page=forms_page)
    if background:
        result["audit_status"] = status_info
    return result
