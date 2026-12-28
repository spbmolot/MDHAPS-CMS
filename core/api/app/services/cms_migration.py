"""Offline conversion and migration planning. Only the apply route persists drafts."""

import csv
import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.config import get_settings
from app.db.core_models import Content, Media
from app.db.models.content_transfer import ImportedSource
from app.services import cms_sources
from app.services.content_import import MAX_FIELD, Article, _rows, _slug
from app.services.content_types import validate_content_fields
from app.services.migration_article import MigrationArticle, canonical, safe_url
from app.services.publication import validate_slug_value
from app.services.themes import block_support, get_active_manifest

LIMIT = 8 * 1024 * 1024
MAX_RECORDS = 1_000
MAX_BATCH = 50
MAX_IMAGES = 1_000
MAX_LINKS = 4_000
_LETTERS = str.maketrans(
    dict(
        zip(
            "абвгдеёжзийклмнопрстуфхцчшщъыьэюяіїєґў",
            "a b v g d e yo zh z i y k l m n o p r s t u f kh ts ch sh shch _ y _ e yu ya i yi ye g u".split(),
            strict=True,
        )
    )
)
_ALLOWED = {"publish", "published", "draft", "future", "pending", "public", "scheduled", "1", "0"}


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def url_key(url: str) -> str:
    return digest("url\n" + canonical(url))


def target_url(theme: str, kind: str, slug: str) -> str | None:
    if theme != "default":
        return None
    return ("/blog/" if kind == "post" else "/") + slug


@dataclass
class Candidate:
    row: dict[str, Any]
    source_key: str = ""
    fingerprint: str = ""
    body: str = ""
    featured: str = ""
    alias: str = ""

    @property
    def keys(self) -> tuple[str, ...]:
        if not self.source_key:
            return ()
        if self.alias and (key := url_key(self.alias)) != self.source_key:
            return self.source_key, key
        return (self.source_key,)


def _wp_alias(item: dict[str, Any], source: str, category: str) -> str:
    # WordPress IDs are scoped to an installation, including its subdirectory.
    # Plain permalinks double as stable keys and can also occur in old links.
    site = safe_url(item.get("source_site"))
    ident = str(item.get("source_id", ""))
    base = urlsplit(site)
    if (
        not base.netloc
        or base.query
        or base.fragment
        or not re.fullmatch(r"[1-9][0-9]{0,19}", ident)
    ):
        return ""
    if source and base.netloc != urlsplit(source).netloc:
        return ""
    param = "p" if category == "post" else "page_id"
    return safe_url(f"{site.rstrip('/')}/?{param}={ident}")


def _restricted(row: dict[str, Any]) -> bool:
    if cms_sources.restricted(row):
        return True
    for key in ("status", "post_status", "source_status"):
        status = row.get(key)
        if status not in (None, "") and str(status).strip().lower() not in _ALLOWED:
            return True
    return False


def _candidate(item: Any, index: int, kind: str) -> Candidate:
    invalid = Candidate({"index": index, "issue": "invalid"})
    skipped = Candidate({"index": index, "issue": "skipped"})
    if not isinstance(item, dict) or None in item:
        return invalid
    fields = item.get("fields", item)
    if not isinstance(fields, dict):
        return invalid
    category = item.get("type") or item.get("content_type_id") or "post"
    if not item or category not in ("page", "post"):
        return skipped
    if kind in ("csv", "json") and (_restricted(item) or _restricted(fields)):
        return skipped
    title = fields.get("title")
    body = fields.get("body", fields.get("content"))
    excerpt = fields.get("excerpt", "")
    raw_slug = item.get("slug") or title
    for field in (title, body, excerpt, raw_slug):
        if not isinstance(field, str) or len(field) > MAX_FIELD or "\0" in field:
            return invalid
        field.encode()
    if not isinstance(title, str) or not isinstance(raw_slug, str) or not title.strip():
        return invalid
    source = safe_url(item.get("url") or item.get("link") or item.get("source_url"))
    if source.startswith("#"):
        source = ""
    source = source.split("#", 1)[0]
    alias = _wp_alias(item, source, category) if kind in ("wp_rest", "wxr") else ""
    source = source or alias
    featured = safe_url(item.get("featured_image_url"), source)
    name = unquote(raw_slug).strip().lower().translate(_LETTERS)
    slug = _slug(name, index, category)
    if not re.search("[a-z0-9]", name) and slug == f"{category}-{index+1}":
        slug = category + "-" + digest(title + source)[:10]
    clean = {"title": title.strip()}
    if excerpt and category == "post":
        extractor = Article()
        extractor.render(excerpt)
        if summary := " ".join(extractor.text).strip():
            clean["excerpt"] = summary
    warnings = set()
    if item.get("slug") and slug != raw_slug:
        warnings.add("slug")
    if kind not in ("csv", "json") and item.get("warnings"):
        warnings.add("partial")
    status = item.get("source_status") or item.get("status")
    row: dict[str, Any] = {
        "index": index,
        "type": category,
        "slug": slug,
        "fields": clean,
        "warnings": sorted(warnings),
    }
    if source:
        row["source_url"] = source
    if isinstance(status, str) and re.fullmatch(r"[\w-]{1,32}", status):
        row["source_status"] = status
    fingerprint = digest(json.dumps([category, clean, body, featured], sort_keys=True))
    # A numeric source id alone has no site namespace. Without a host, deduplicate
    # only the exact same record, not articles from different blogs sharing an id.
    key = (
        url_key(source)
        if urlsplit(source).netloc
        else digest(json.dumps([kind, source, raw_slug, fingerprint]))
    )
    return Candidate(row, key, fingerprint, body, featured, alias)


def parse_migration(data: str, format_: str) -> tuple[str, list[Candidate]]:
    try:
        if len(data.encode()) > LIMIT:
            raise HTTPException(413, "too_large")
        source = data.lstrip("\ufeff").strip()
        if "\0" in source:
            raise ValueError
        kind = cms_sources.detect(source)
        if format_ not in ("auto", kind):
            raise ValueError
        rows = (
            _rows(source, kind)
            if kind in ("csv", "json", "wxr")
            else cms_sources.rows(source, kind)
        )
        candidates = []
        seen: set[str] = set()
        for index, item in enumerate(rows):
            if index >= MAX_RECORDS:
                raise HTTPException(413, "too_many")
            try:
                candidate = _candidate(item, index, kind)
            except (ValueError, AssertionError):
                candidate = Candidate({"index": index, "issue": "invalid"})
            if candidate.source_key:
                if not seen.isdisjoint(candidate.keys):
                    candidate = Candidate(
                        {"index": index, "issue": "skipped", "warnings": ["partial"]}
                    )
                else:
                    seen.update(candidate.keys)
            candidates.append(candidate)
        if not candidates:
            raise ValueError
        return kind, candidates
    except (ValueError, RecursionError, ElementTree.ParseError, csv.Error, AssertionError) as exc:
        raise HTTPException(422, "invalid_export") from exc


def normalize_plan(pairs: list[Any], items: list[Candidate]) -> dict[int, str]:
    plan: dict[int, str] = {}
    for pick in pairs:
        if pick.index in plan or pick.index >= len(items) or not items[pick.index].source_key:
            raise HTTPException(422, "invalid_selection")
        try:
            plan[pick.index] = validate_slug_value(pick.slug)
        except ValueError as exc:
            raise HTTPException(422, "invalid_slug") from exc
    return plan


async def validate_media(
    session: AsyncSession, requested: dict[str, str], private_urls: frozenset[str] = frozenset()
) -> None:
    paths = set(requested.values()) - private_urls
    if any(
        not safe_url(k)
        or (v not in private_urls and (not v.startswith("/uploads/") or not safe_url(v)))
        for k, v in requested.items()
    ):
        raise HTTPException(422, "invalid_media")
    if not paths:
        return
    found = set(
        await session.scalars(
            select(Media.url).where(
                Media.url.in_(paths),
                Media.mime_type.in_(("image/png", "image/jpeg", "image/webp", "image/gif")),
            )
        )
    )
    if paths != found:
        raise HTTPException(422, "invalid_media")


async def _receipts(session: AsyncSession, keys: set[str]) -> dict[str, Any]:
    lookup = {}
    ordered = sorted(keys)
    for start in range(0, len(ordered), 500):
        for result in await session.execute(
            select(
                ImportedSource.source_key,
                ImportedSource.fingerprint,
                Content.slug,
                Content.content_type_id,
            )
            .join(Content, Content.id == ImportedSource.content_id)
            .where(ImportedSource.source_key.in_(ordered[start : start + 500]))
        ):
            lookup[result.source_key] = result
    return lookup


async def _occupied(session: AsyncSession, slugs: set[str]) -> set[tuple[str, str]]:
    if not slugs:
        return set()
    return {
        (r.content_type_id, r.slug)
        for r in await session.execute(
            select(Content.content_type_id, Content.slug).where(
                Content.content_type_id.in_(("page", "post")), Content.slug.in_(slugs)
            )
        )
    }


async def _conflicts(session: AsyncSession, records: list[Candidate], reserved: set[str]) -> None:
    valid = [c.row for c in records if not c.row.get("issue")]
    used = await _occupied(session, {r["slug"] for r in valid})
    pending = []
    for row in valid:
        key = row["type"], row["slug"]
        if key[0] == "page" and key[1] in reserved:
            row["issue"] = "reserved"
        elif key in used:
            row["issue"] = "duplicate"
        if "issue" in row:
            pending.append(row)
        used.add(key)
    # Allocate suggestions as a set, querying only candidate slugs, never the entire site.
    suffixes: dict[tuple[str, str], int] = {}
    for attempt in range(5):
        if not pending:
            break
        batch = set()
        for row in pending:
            prefix = row["slug"][:240].rstrip("-")
            key = row["type"], prefix
            suffix = suffixes.get(key, 1)
            while True:
                suffix += 1
                number = str(suffix) if attempt < 4 else digest(f"{prefix}:{suffix}")[:10]
                candidate = f"{prefix}-{number}"
                if (row["type"], candidate) not in used and candidate not in reserved:
                    break
            suffixes[key] = suffix
            row["proposed_slug"] = candidate
            batch.add(candidate)
            used.add((row["type"], candidate))
        occupied = await _occupied(session, batch)
        pending = [r for r in pending if (r["type"], r["proposed_slug"]) in occupied]
    for row in pending:
        row.pop("proposed_slug", None)


def _convert(
    records: list[Candidate],
    definitions: dict[str, Any],
    targets: dict[str, str],
    media: dict[str, str],
    *,
    final: bool,
) -> set[str]:
    references: set[str] = set()
    size = 0
    images: set[str] = set()
    for candidate in records:
        row = candidate.row
        if not candidate.source_key or (final and row.get("issue") in ("invalid", "schema")):
            continue
        article = MigrationArticle(row.get("source_url", ""), targets, media)
        try:
            body = article.render(candidate.body, candidate.featured)
        except (ValueError, RecursionError, AssertionError):
            body = ""
        if not final:
            references.update(article.references)
            if len(references) > MAX_LINKS:
                raise HTTPException(413, "too_many")
        if article.images:
            row["media"] = list(article.images)
            images.update(article.images)
            if len(images) > MAX_IMAGES:
                raise HTTPException(413, "too_many")
        if not body:
            if row.get("issue") != "imported":
                row["issue"] = "invalid"
        row["fields"]["body"] = body
        size += len(body.encode())
        if size > LIMIT * 2:
            raise HTTPException(413, "too_large")
        if not row.get("issue"):
            _, errors = validate_content_fields(definitions[row["type"]], row["fields"])
            if errors:
                row["errors"] = errors
                row["issue"] = "schema"
        if final or row.get("issue") in ("invalid", "schema"):
            row["warnings"] = sorted(set(row["warnings"]) | article.warnings)
    return references


async def prepare_migration(
    session: AsyncSession,
    data: str,
    format_: str,
    plan: list[Any],
    media: dict[str, str],
    selection: list[Any] | None = None,
    *,
    private_urls: frozenset[str] = frozenset(),
    limit: int = MAX_RECORDS,
) -> tuple[str, str, list[Candidate]]:
    from app.api.content import content_type_definition

    kind, records = await run_in_threadpool(parse_migration, data, format_)
    records = records[:limit]
    picked = normalize_plan(plan, records)
    if selection is not None:
        current = normalize_plan(selection, records)
        if (
            not current
            or len(current) > MAX_BATCH
            or any(picked.get(i) != slug for i, slug in current.items())
        ):
            raise HTTPException(422, "invalid_selection")
    await validate_media(session, media, private_urls)
    settings = get_settings()
    support = block_support(*get_active_manifest(settings))
    definitions = {
        name: await content_type_definition(session, settings, name)
        for name in sorted({c.row["type"] for c in records if c.source_key})
    }
    receipts = await _receipts(session, {k for c in records for k in c.keys})
    for candidate in records:
        if not candidate.source_key:
            continue
        row = candidate.row
        row["slug"] = picked.get(row["index"], row["slug"])
        if previous := next((receipts[k] for k in candidate.keys if k in receipts), None):
            row.update(issue="imported", slug=previous.slug, type=previous.content_type_id)
            if candidate.fingerprint != previous.fingerprint:
                row["warnings"].append("changed")
        row["target_url"] = target_url(support.theme, row["type"], row["slug"])
        if not row["target_url"]:
            row["warnings"].append("theme")
    references = await run_in_threadpool(_convert, records, definitions, {}, media, final=False)
    # An unselected row cannot reserve a name chosen for one of the selected drafts.
    ordered = sorted(records, key=lambda c: c.row["index"] not in picked)
    await _conflicts(session, ordered, set(support.reservedSlugs + support.locales))
    if selection is not None:
        for i in picked:
            proposed = records[i].row
            issue = proposed.get("issue")
            if issue == "imported" and i not in current:
                continue
            if issue in ("duplicate", "imported"):
                raise HTTPException(409, "duplicate")
            if issue:
                raise HTTPException(422, "invalid_selection")
    # Match links to earlier files too, resolving the *current* slug after editorial renames.
    links = {url_key(url): url for url in references if urlsplit(url).netloc}
    targets = {}
    for key, saved in (await _receipts(session, set(links))).items():
        url = target_url(support.theme, saved.content_type_id, saved.slug)
        if url:
            targets[links[key]] = url
    for item in records:
        row = item.row
        if (
            row.get("target_url")
            and row.get("source_url")
            and (
                row.get("issue") == "imported"
                or (not row.get("issue") and (not picked or row["index"] in picked))
            )
        ):
            targets[canonical(row["source_url"])] = row["target_url"]
            if item.alias:
                targets[canonical(item.alias)] = row["target_url"]
    await run_in_threadpool(_convert, records, definitions, targets, media, final=True)
    if selection is not None and any(
        records[i].row.get("issue") not in (None, "imported") for i in picked
    ):
        raise HTTPException(422, "invalid_selection")
    return kind, support.theme, records
