"""One bounded read from a verified WordPress site. Source bodies live in memory only."""

import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

from fastapi import BackgroundTasks, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.wp_jobs import WordPressJob
from app.security.auth import TokenData
from app.services import domain_migration, domain_proof, transfer_images, transfer_stage, wp_apply
from app.services.migration_article import safe_url
from scripts import export_wordpress as wp

MAX_RECORDS = 100_000


@dataclass
class Page:
    collection: str
    number: int
    total: int
    items: list[wp_apply.Item]
    pictures: dict[str, transfer_images.Picture] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)


def collections(job: WordPressJob) -> list[str]:
    return ["posts", "pages"] if job.wp_type == "both" else [job.wp_type]


async def authority(owner: str, identifier: str, site: str = "") -> transfer_stage.State:
    try:
        state = await transfer_stage.read(owner, identifier)
    except HTTPException as exc:
        if exc.status_code == 404:
            raise HTTPException(410, "proof_expired") from exc
        raise
    if state.get("state") != "verified" or not state.get("token") or not state.get("site"):
        raise HTTPException(409, "invalid_stage")
    if site and state["site"] != site:
        raise HTTPException(409, "site_mismatch")
    if state.get("proof_until", 0) <= time.time():
        raise HTTPException(410, "proof_expired")
    if state["requests"] >= transfer_stage.MAX_REQUESTS:
        raise HTTPException(429, "transfer_limit")
    return state


def fetch(
    job: WordPressJob, budget: transfer_stage.RequestBudget, featured: dict[int, str]
) -> tuple[Page, domain_proof.Remote]:
    remote = domain_migration.verified(budget)
    cursor = dict(job.cursor)
    kind = collections(job)[cursor.get("index", 0)]
    number = cursor.get("pages", 0) + 1
    query = wp.Query(
        job.site, [kind], job.batch_size, None, None, None, job.media, transfer_images.MAX_COUNT
    )
    position = {"pages": number - 1, "total": cursor.get("total", 0)}
    try:
        raw = wp.read_page(remote, query, kind, position)
    except domain_proof.ExportError as exc:
        if "collection changed" in str(exc):
            raise HTTPException(409, "source_changed") from exc
        raise
    totals = {**cursor.get("totals", {}), kind: position["total"]}
    if position["total"] < 0 or sum(totals.values()) > MAX_RECORDS:
        raise HTTPException(413, "too_many")
    if job.phase == "apply" and position["total"] != cursor.get("totals", {}).get(kind):
        raise HTTPException(409, "source_changed")
    last = cursor.get("last", 0)
    prepared, restricted = [], {}
    for entry in raw:
        ident = entry.get("id") if isinstance(entry, dict) else None
        if not isinstance(ident, int) or isinstance(ident, bool) or not last < ident <= 2**63 - 1:
            raise HTTPException(409, "source_changed")
        last = ident
        try:
            row = wp.public_record(entry, kind, remote)
        except domain_proof.ExportError:
            row = None
        if row is None:
            param = "p" if kind == "posts" else "page_id"
            restricted[ident] = wp_apply.Item(
                kind[:-1], ident, f"{job.site}/?{param}={ident}", issue="restricted"
            )
            continue
        media_id = row.get("featured_media")
        if media_id and job.media:
            if media_id not in featured:
                path, _ = wp.image_paths(row, remote)
                if path:
                    featured[media_id] = remote.origin + path
            if media_id in featured:
                row["featured_image_url"] = featured[media_id]
        prepared.append(row)
    converted = {x.wp_id: x for x in wp_apply.inspect_batch(job.site, prepared)} if prepared else {}
    all_rows = {**converted, **restricted}
    items = [all_rows[row["id"]] for row in raw]
    page = Page(kind, number, position["total"], items)
    for row, item in zip(raw, items, strict=True):
        media_id = row.get("featured_media")
        if (
            not item.issue
            and isinstance(media_id, int)
            and not isinstance(media_id, bool)
            and media_id > 0
            and media_id not in featured
        ):
            url = f"{job.site}/wp-json/wp/v2/media/{media_id}"
            item.images.append(url)
            page.errors[url] = "unavailable" if job.media else "media_disabled"
    return page, remote


def download(page: Page, remote: domain_proof.Remote, reusable: dict[str, str]) -> None:
    """Untrusted HTML never supplies a network destination outside the uploads allowlist."""
    requested = dict.fromkeys(url for row in page.items if not row.issue for url in row.images)
    size = 0
    attempts = 0
    for url in requested:
        if url in page.errors or url in reusable:
            continue
        path = remote.image_path(url)
        if not path or not safe_url(url):
            page.errors[url] = "external"
            continue
        if attempts >= transfer_images.MAX_COUNT or size >= transfer_images.MAX_TOTAL:
            page.errors[url] = "transfer_limit"
            continue
        attempts += 1
        try:
            body, headers = remote.get(
                quote(path, safe="/()%"),
                image=True,
                max_bytes=min(transfer_images.MAX_BYTES, transfer_images.MAX_TOTAL - size),
            )
            picture = transfer_images.clean(
                body, headers["content-type"].partition(";")[0].strip().lower()
            )
            if size + len(picture.data) > transfer_images.MAX_TOTAL:
                page.errors[url] = "transfer_limit"
                continue
            size += len(picture.data)
            page.pictures[url] = picture
        except (domain_proof.ProofError, domain_proof.PolicyError):
            raise
        except domain_proof.ExportError:
            page.errors[url] = "unavailable"
        except HTTPException as exc:
            if exc.detail not in ("invalid_media", "too_large"):
                raise
            page.errors[url] = "invalid_media"


async def promote(
    session: AsyncSession,
    user: TokenData,
    background: BackgroundTasks,
    job: WordPressJob,
    page: Page,
    reusable: dict[str, str],
) -> tuple[dict[str, str], dict[Any, bytes]]:
    local = {url: reusable[url] for item in page.items for url in item.images if url in reusable}
    if not page.pictures:
        return local, {}
    prepared = {p.digest: p for p in page.pictures.values()}
    urls = {url: transfer_images.url(job.id, pic.digest) for url, pic in page.pictures.items()}
    state = {"id": job.id, "images": {k: p.info for k, p in prepared.items()}}
    rows = [{"fields": {"body": f'<img src="{src}">'}} for src in set(urls.values())]
    promoted, pending = await transfer_images.promote(
        session, user, state, rows, background, prepared=prepared
    )
    await session.flush()
    local.update({url: promoted[src] for url, src in urls.items()})
    return local, pending
