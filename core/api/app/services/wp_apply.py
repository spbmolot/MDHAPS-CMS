"""WordPress batches. The caller commits the drafts and the checkpoint together.

There are no network reads of the source here. Only the in-memory Item carries
the transient body. A Baseline stores enough to detect an edit on either side
without keeping a second, unbounded copy of the source site.
"""

import json
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import BackgroundTasks, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import content
from app.api.content_types import overlay, stale_schema
from app.api.editorial import CLOSED
from app.config import get_settings
from app.core.datetimes import utc_now
from app.core.webhooks import WebhookEvent
from app.db.core_models import Content
from app.db.models.content_transfer import ImportedSource
from app.db.models.content_type import ContentType
from app.db.models.editorial import EditorialRevision
from app.db.models.translation import ContentTranslation
from app.db.models.webhook import Webhook
from app.security.auth import TokenData
from app.services import cms_migration as migration
from app.services import cms_sources, events, sync_jobs
from app.services.audit import record_audit
from app.services.content_types import row_to_dict
from app.services.migration_article import MigrationArticle, canonical, safe_url
from app.services.plugins import Caller, active_plugins
from app.services.publication import prepare_fields_for_write, validate_slug_value
from app.services.search_indexer import content_to_dict
from app.services.themes import block_support, get_active_manifest

Key = tuple[str, int]
Fields = dict[str, Any]


@dataclass
class Item:
    kind: str
    wp_id: int
    source_url: str
    alias: str = ""
    slug: str = ""
    source_hash: str = ""
    links: list[str] = field(default_factory=list)
    images: list[str] = field(default_factory=list)
    issue: str = ""
    candidate: migration.Candidate | None = field(default=None, repr=False)

    @property
    def key(self) -> Key:
        return self.kind, self.wp_id


@dataclass(frozen=True)
class Baseline:
    content_id: str
    version: int
    source_hash: str
    target_url: str
    content_hash: str


@dataclass
class Result:
    state: str
    reason: str = ""
    content_id: str = ""
    version: int = 0
    source_hash: str = ""
    target_url: str = ""
    content_hash: str = ""


def _hash(value: object) -> str:
    return migration.digest(json.dumps(value, sort_keys=True, separators=(",", ":")))


def _content_hash(row: Content) -> str:
    return _hash([row.content_type_id, row.slug, row.fields, row.meta])


class _Inventory(MigrationArticle):
    """Report exceeding the sanitizer's per-row URL budget instead of truncating silently."""

    overflow = False

    def link(self, raw: str) -> str:
        href = super().link(raw)
        if (
            len(self.references) == 128
            and href
            and not href.startswith(("#", "mailto:", "tel:"))
            and canonical(href) not in self.references
        ):
            self.overflow = True
        return href

    def image(self, raw: str, alt: str = "") -> None:
        super().image(raw, alt)
        if (
            len(self.images) == 128
            and (src := safe_url(raw, self.source))
            and src not in self.images
        ):
            self.overflow = True


def _inspect(site: str, row: Fields, index: int) -> Item:
    ident, kind = row.get("id"), row.get("type")
    if (
        isinstance(ident, bool)
        or not isinstance(ident, int)
        or not 0 < ident < 10**20
        or kind not in ("post", "page")
    ):
        return Item("", 0, "", issue="invalid")
    param = "p" if kind == "post" else "page_id"
    alias = f"{site}/?{param}={ident}"
    link = safe_url(row.get("link"))
    if not link or not link.startswith(site + "/"):
        link = alias
    item = Item(kind, ident, link.split("#", 1)[0], alias)
    if (
        row.get("status") != "publish"
        or cms_sources.restricted(row)
        or any(
            isinstance(part, dict) and cms_sources.restricted(part)
            for part in (row.get("title"), row.get("content"), row.get("excerpt"))
        )
    ):
        item.issue = "restricted"
        return item

    try:
        # Reuse the file import's title extraction, transliteration, receipts
        # and HTML allowlist. Only the verified installation supplies the alias.
        raw = cms_sources._wp({**row, "source_site": site, "link": item.source_url})
        candidate = migration._candidate(raw, index, "wp_rest")
        if not candidate.source_key or not candidate.alias:
            item.issue = "invalid"
            return item
        item.slug = validate_slug_value(candidate.row["slug"])
        item.source_hash = _hash(
            [candidate.fingerprint, item.source_url, item.slug, row.get("featured_media")]
        )
        article = _Inventory(item.source_url, {}, {})
        body = article.render(candidate.body, candidate.featured)
        item.links = sorted(article.references)
        item.images = list(article.images)
        if article.overflow:
            item.issue = "too_many"
        elif not body and not item.images:
            item.issue = "empty"
        else:
            item.candidate = candidate
    except (ValueError, RecursionError, AssertionError) as exc:
        item.issue = "empty" if str(exc) == "Empty content" else "invalid"
    return item


def inspect_batch(site: str, rows: list[Fields]) -> list[Item]:
    """Inspect a verified, size-limited list from export_wordpress.public_record."""
    origin = safe_url(site).rstrip("/")
    path = urlsplit(origin)
    if not path.netloc or path.query or path.fragment:
        raise HTTPException(422, "invalid_site")
    if len(rows) > migration.MAX_BATCH:
        raise HTTPException(413, "too_many")
    items = []
    size = links = images = 0
    for i, row in enumerate(rows):
        size += len(json.dumps(row, ensure_ascii=False, separators=(",", ":")).encode())
        if size > migration.LIMIT:
            raise HTTPException(413, "too_large")
        item = _inspect(origin, row, i)
        links += len(item.links)
        images += len(item.images)
        if links > migration.MAX_LINKS or images > migration.MAX_IMAGES:
            item.issue = "too_many"
            item.links, item.images, item.candidate = [], [], None
        items.append(item)
    return items


async def _local(
    session: AsyncSession, previous: dict[Key, Baseline], *, lock: bool
) -> tuple[dict[str, Content], dict[Key, str]]:
    """Bound parameter counts and memory for both regular batches and cancellation."""
    ids = sorted({b.content_id for b in previous.values() if b.content_id})
    rows: dict[str, Content] = {}
    edited: set[str] = set()
    for start in range(0, len(ids), 400):
        query = select(Content).where(Content.id.in_(ids[start : start + 400])).order_by(Content.id)
        if lock:
            query = query.with_for_update()
        # Take the locks before inspecting child revisions and translations.
        batch = list(await session.scalars(query.execution_options(populate_existing=True)))
        rows.update((r.id, r) for r in batch)
        keys = [r.id for r in batch]
        if keys:
            edited.update(
                await session.scalars(
                    select(EditorialRevision.content_id).where(
                        EditorialRevision.content_id.in_(keys),
                        EditorialRevision.state.not_in(CLOSED),
                    )
                )
            )
            edited.update(
                await session.scalars(
                    select(ContentTranslation.content_id).where(
                        ContentTranslation.content_id.in_(keys)
                    )
                )
            )
    states = {}
    for key, base in previous.items():
        saved = rows.get(base.content_id)
        if saved is None:
            states[key] = "missing"
        elif saved.status != "draft" or saved.publish_at or saved.unpublish_at:
            states[key] = "published"
        elif (
            saved.id in edited
            or saved.version != base.version
            or _content_hash(saved) != base.content_hash
        ):
            states[key] = "edited"
        else:
            states[key] = "untouched"
    return rows, states


async def local_states(session: AsyncSession, previous: dict[Key, Baseline]) -> dict[Key, str]:
    """Cancellation is a classification, never a deletion or publication."""
    keys = list(previous)
    states: dict[Key, str] = {}
    for start in range(0, len(keys), migration.MAX_BATCH):
        part = {k: previous[k] for k in keys[start : start + migration.MAX_BATCH]}
        _, current = await _local(session, part, lock=False)
        states.update(current)
    return states


def _decide(
    item: Item,
    base: Baseline | None,
    saved: Content | None,
    local: str,
    receipts: dict[str, ImportedSource],
    theme: str,
) -> Result:
    # Never advance a baseline on conflict. Even repeated comparisons must still
    # show the editor's version and the remote edit as two independent changes.
    target = migration.target_url(theme, saved.content_type_id, saved.slug) if saved else ""
    result = Result("skipped", target_url=target or "")
    if base:
        result.content_id, result.version = base.content_id, base.version
        result.content_hash, result.source_hash = base.content_hash, base.source_hash
    if item.issue or not item.candidate:
        result.reason = item.issue or "invalid"
        return result

    existing = [receipts[k] for k in item.candidate.keys if k in receipts]
    if not base:
        if existing:
            result.reason = "imported"
            if len({r.content_id for r in existing}) > 1:
                result.state, result.reason = "conflict", "different_source"
            elif any(r.fingerprint != item.candidate.fingerprint for r in existing):
                result.state = "conflict"
        else:
            result.state = "new"
            result.target_url = migration.target_url(theme, item.kind, item.slug) or ""
        return result

    if not saved:
        result.state, result.reason = "conflict", "missing"
    elif (
        item.kind != saved.content_type_id
        or not item.alias
        or migration.url_key(item.alias) not in receipts
        or any(r.content_id != saved.id for r in existing)
    ):
        # Even if the slug was reused, a different WP identity may not take
        # over the existing draft. A permalink may change, a WP ID may not.
        result.state, result.reason = "conflict", "different_source"
    elif local != "untouched":
        result.state, result.reason = (
            ("conflict", "both_changed")
            if base.source_hash != item.source_hash
            else ("edited", local)
        )
    else:
        result.state = "unchanged" if base.source_hash == item.source_hash else "changed"
    return result


async def _plan(
    session: AsyncSession, items: list[Item], previous: dict[Key, Baseline], *, lock: bool
) -> tuple[list[Result], dict[str, Content], dict[str, ImportedSource]]:
    if len(items) > migration.MAX_BATCH:
        raise HTTPException(413, "too_many")
    support = block_support(*get_active_manifest(get_settings()))
    reserved = set(support.locales + support.reservedSlugs)
    subset = {
        item.key: previous[item.key]
        for item in items
        if item.key in previous and previous[item.key].content_id
    }
    rows, states = await _local(session, subset, lock=lock)
    keys = {k for item in items if item.candidate for k in item.candidate.keys}
    query = (
        select(ImportedSource)
        .where(ImportedSource.source_key.in_(keys))
        .order_by(ImportedSource.source_key)
    )
    receipts = {
        r.source_key: r for r in await session.scalars(query.with_for_update() if lock else query)
    }
    used = await migration._occupied(session, {i.slug for i in items if i.slug})
    claimed: set[str] = set()
    plan = []
    for item in items:
        base = subset.get(item.key)
        saved = rows.get(base.content_id) if base else None
        result = _decide(item, base, saved, states.get(item.key, ""), receipts, support.theme)
        if item.candidate and not item.issue:
            if not claimed.isdisjoint(item.candidate.keys):
                result.state, result.reason = "conflict", "different_source"
            claimed.update(item.candidate.keys)
        if result.state == "new":
            key = item.kind, item.slug
            if item.kind == "page" and item.slug in reserved:
                result = Result("skipped", "reserved")
            elif key in used:
                result = Result("skipped", "duplicate")
            used.add(key)
        plan.append(result)
    return plan, rows, receipts


async def compare_batch(
    session: AsyncSession, items: list[Item], previous: dict[Key, Baseline]
) -> list[Result]:
    """Read-only comparison, including for a fresh, never-initialized site."""
    plan, _, _ = await _plan(session, items, previous, lock=False)
    return plan


def _render(item: Item, targets: dict[str, str], media: dict[str, str]) -> Fields:
    candidate = item.candidate
    assert candidate is not None
    # Only local routes generated by the migration plan may replace a link.
    routes = {
        url: dest
        for url in item.links
        if (dest := targets.get(url)) and re.fullmatch(r"/(?:blog/)?[a-z0-9-]{1,255}", dest)
    }
    article = MigrationArticle(item.source_url, routes, media)
    body = article.render(candidate.body, candidate.featured)
    return {**candidate.row["fields"], "body": body}


@dataclass
class _Write:
    row: Content
    item: Item
    result: Result
    before: Fields | None


async def _prepare(
    session: AsyncSession,
    user: TokenData,
    item: Item,
    result: Result,
    saved: Content | None,
    definition: Fields | None,
    fields: Fields,
    *,
    hooks: bool,
) -> _Write | None:
    if not definition or not fields["body"]:
        result.state, result.reason = "skipped", "schema" if not definition else "empty"
        return None
    previous = saved.fields if saved else None
    meta = saved.meta if saved else None
    if saved:
        # A plugin may have introduced other fields. Replace only those managed
        # by the WordPress adapter, including an excerpt removed at the source.
        merged = dict(saved.fields)
        if item.kind == "post":
            merged.pop("excerpt", None)
        fields = {**merged, **fields}
    if hooks:
        try:
            fields, meta = await content.plugins_before_save(
                session,
                Caller(user),
                content_type=item.kind,
                slug=saved.slug if saved else item.slug,
                status_="draft",
                fields=fields,
                meta=meta,
                previous=saved,
            )
        except HTTPException as exc:
            if exc.status_code != 422:
                raise  # unavailable or broken host: roll back the entire checkpoint
            result.state, result.reason = "skipped", "plugin"
            return None
    try:
        checked = prepare_fields_for_write(definition, fields, previous=previous)
    except HTTPException as exc:
        if exc.status_code != 422:
            raise
        result.state, result.reason = "skipped", "schema"
        return None

    before = content.audit_content_snapshot(saved) if saved else None
    if saved:
        row = saved
        if row.fields == checked and row.meta == meta:
            result.state = "unchanged"
        else:
            row.fields, row.meta = checked, meta
            row.updated_at, row.updated_by = utc_now(), user.user_id
            row.version += 1
            result.state = "updated"
    else:
        row = Content(
            id=str(uuid4()),
            content_type_id=item.kind,
            slug=item.slug,
            fields=checked,
            meta=meta,
            status="draft",
            version=1,
            created_by=user.user_id,
            updated_by=user.user_id,
        )
        session.add(row)
        result.state = "created"
    result.content_id, result.version = row.id, row.version
    result.source_hash, result.content_hash = item.source_hash, _content_hash(row)
    return _Write(row, item, result, before)


async def _record(
    session: AsyncSession,
    user: TokenData,
    background: BackgroundTasks,
    write: _Write,
    receipts: dict[str, ImportedSource],
    *,
    subscribers: bool,
) -> None:
    row, candidate = write.row, write.item.candidate
    assert candidate is not None
    for key in candidate.keys:
        if key in receipts:
            receipts[key].fingerprint = candidate.fingerprint
        else:
            session.add(
                ImportedSource(source_key=key, content_id=row.id, fingerprint=candidate.fingerprint)
            )
    if write.result.state == "unchanged":
        return
    action = "create" if write.before is None else "update"
    content.snapshot_version(session, row, change_type=action, user_id=user.user_id)
    payload = content.audit_content_snapshot(row)
    if write.before is not None:
        payload["changes"] = content.audit_content_changes(write.before, payload)
    record_audit(session, user, "content." + action, "content", row.id, payload=payload)
    previous = row.slug if write.before is not None else None
    if subscribers:
        event = (
            WebhookEvent.CONTENT_CREATED if write.before is None else WebhookEvent.CONTENT_UPDATED
        )
        await events.emit_content_event(
            session,
            background,
            event,
            row,
            previous_status="draft" if previous else None,
            previous_slug=previous,
            dispatch_sync=False,
        )
    else:
        # Keep the transactional outbox. Avoid two plugin/webhook queries per
        # draft and 10,500 immediate network calls while the import runs.
        snapshot = content_to_dict(row)
        sync_jobs.enqueue_content(session, snapshot, previous)
        if previous:
            background.add_task(events.handle_content_event, {}, snapshot, previous)


async def apply_batch(
    session: AsyncSession,
    user: TokenData | None,
    background: BackgroundTasks,
    items: list[Item],
    previous: dict[Key, Baseline],
    targets: dict[str, str],
    media: dict[str, str],
) -> list[Result]:
    """Stage a bounded batch. Caller persists successful baselines and commits.

    A rejected row has an individual reason. Concurrent ORM writes, database
    errors and unavailable hooks abort the caller's transaction, so a retry
    compares against fresh state and never advances a half-written cursor.
    """
    if not user or not user.can("content:write") or user.auth_type == "api_key":
        raise HTTPException(403, "forbidden")
    plan, rows, receipts = await _plan(session, items, previous, lock=True)
    work = [
        (item, result)
        for item, result in zip(items, plan, strict=True)
        if result.state in ("new", "changed")
        or (result.state == "unchanged" and (item.images or item.links))
    ]
    if not work:
        return plan
    # Only promoted, verified library images that belong to this batch.
    local_media = {src: media[src] for item, _ in work for src in item.images if src in media}
    await migration.validate_media(session, local_media)
    # Read the registry directly. Its lazy initializer can commit an open
    # transaction on its first call and must only run before starting a job.
    query = (
        select(ContentType)
        .where(ContentType.name.in_({i.kind for i, _ in work}))
        .with_for_update(read=True)
        .execution_options(populate_existing=True)
    )
    stored = {r.name: row_to_dict(r) for r in await session.scalars(query)}
    plugins = await active_plugins(session)
    definitions = overlay(stored, plugins)
    hooks = {name for plugin in plugins for name in (plugin.hooks or [])}
    subscribers = bool(
        {WebhookEvent.CONTENT_CREATED, WebhookEvent.CONTENT_UPDATED} & hooks
        or await session.scalar(select(Webhook.id).where(Webhook.is_active.is_(True)).limit(1))
    )
    prepared = []
    for item, result in work:
        try:
            fields = _render(item, targets, local_media)
        except (ValueError, RecursionError, AssertionError):
            result.state, result.reason = "skipped", "invalid"
            continue
        saved = rows.get(result.content_id)
        if saved:
            old_body = str(saved.fields.get("body", ""))
            if result.state == "unchanged" and old_body == fields["body"]:
                continue
            # An unavailable asset must not strip already imported media on
            # refresh. Do not advance the baseline until the next successful run.
            if any(src not in local_media for src in item.images):
                previous_images = re.findall(r'<img src="(/uploads/[^"]+)"', old_body)
                if any(f'<img src="{path}"' not in fields["body"] for path in previous_images):
                    result.state, result.reason = "conflict", "media_missing"
                    continue
        pending = await _prepare(
            session,
            user,
            item,
            result,
            saved,
            definitions.get(item.kind),
            fields,
            hooks="content.beforeSave" in hooks,
        )
        if pending:
            prepared.append(pending)
    if prepared:
        # FK order and optimistic version checks before snapshots and receipts.
        await content.flush_content_change(session)
        # SQLite ignores FOR SHARE. With the writer lock acquired, check
        # that no content type changed during the plugin callbacks.
        if session.get_bind().dialect.name == "sqlite":
            if stored != {r.name: row_to_dict(r) for r in await session.scalars(query)}:
                raise stale_schema()
        for write in prepared:
            await _record(session, user, background, write, receipts, subscribers=subscribers)
        await session.flush()
    for result in plan:
        if result.state == "skipped" and not result.content_id:
            result.target_url = ""
    return plan
