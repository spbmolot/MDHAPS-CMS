"""Search indexing of content in Meilisearch.

Documents are indexed right after every content change (see app.services.events)
and can be rebuilt from the database with reindex() / scripts/reindex_search.py.
Drafts are indexed too: the search API only shows them to editors.
"""

import html
import re
from collections import defaultdict
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.core.datetimes import normalize_datetime_to_utc
from app.core.logging import get_logger
from app.core.search import (
    IndexCheck,
    clear_content_index,
    content_index_name,
    delete_content_from_index,
    index_content_batch,
    missing_public_indexes,
    setup_content_indexes,
    staged_indexes,
)
from app.db.core_models import Content
from app.db.models.content_type import ContentType
from app.db.models.translation import ContentTranslation, Locale
from app.db.session import get_session_context
from app.services.localization import overlay_translation_fields
from app.services.sync_jobs import rebuild_lease

logger = get_logger(__name__)


_TAG = re.compile(r"<[^>]+>")


def html_to_text(value: Any) -> str:
    """Rich text fields hold HTML; index their text so words glued to tags are found."""
    if not isinstance(value, str):
        return ""
    return " ".join(html.unescape(_TAG.sub(" ", value)).split())


def _iso(value: Any) -> str | None:
    return value.isoformat() if hasattr(value, "isoformat") else value


async def _search_schemas(session: AsyncSession) -> dict[str, list[dict[str, Any]]]:
    """Use the effective schema, including enabled plugins, once per indexing run."""
    from app.api.content_types import with_plugin_types

    schemas = await with_plugin_types(session, get_settings())
    return {name: definition["fields"] for name, definition in schemas.items()}


def _nested_text(definitions: list[dict[str, Any]], values: Any, *, root: bool = True) -> Iterator[str]:
    """Only index declared text leaves. Skip media, references and unknown data."""
    if not isinstance(values, dict):
        return
    for field in definitions:
        value = values.get(field["name"])
        kind = field["type"]
        if kind == "object":
            yield from _nested_text(field.get("children") or [], value, root=False)
        elif kind == "array" and isinstance(value, list):
            item = field.get("item") or {}
            if item.get("type") in {"text", "textarea", "richtext"}:
                for row in value:
                    if text := html_to_text(row):
                        yield text
            elif item.get("children"):
                for row in value:
                    yield from _nested_text(item["children"], row, root=False)
        elif kind == "blocks" and isinstance(value, list):
            variants = {b["name"]: b["children"] for b in field.get("block_types") or []}
            for block in value:
                if isinstance(block, dict) and isinstance(block.get("type"), str):
                    yield from _nested_text(variants.get(block["type"], []), block, root=False)
        elif not root and kind in {"text", "textarea", "richtext"}:
            if text := html_to_text(value):
                yield text


def build_search_document(
    content: dict[str, Any],
    fields: dict[str, Any] | None = None,
    definitions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Flatten a content snapshot (see content_to_dict) into a search document."""
    source_fields = (content.get("fields") or {}) if fields is None else fields
    # A custom schema can reuse any of the standard flat search attribute names.
    flat = {key: value for key, value in source_fields.items() if not isinstance(value, list | dict)}
    body = html_to_text(flat.get("body"))
    extra = _nested_text(definitions or [], source_fields)
    tags = source_fields.get("tags", [])
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    elif isinstance(tags, list):
        tags = [t for t in tags if isinstance(t, str)]
    else:
        tags = []

    return {
        "id": content["id"],
        "source_version": content.get("version"),
        "content_type_id": content["content_type_id"],
        "slug": content["slug"],
        "status": content["status"],
        "published_at": _iso(content.get("published_at")),
        "created_at": _iso(content.get("created_at")),
        "updated_at": _iso(content.get("updated_at")),
        "tenant_id": content.get("tenant_id"),
        "title": flat.get("title", ""),
        "excerpt": flat.get("excerpt", ""),
        "body": " ".join(filter(None, (body, *extra))),
        "author": flat.get("author", ""),
        "tags": tags,
        "category": flat.get("category", ""),
    }


def build_translation_search_document(
    content: dict[str, Any],
    translation_fields: dict[str, Any],
    definitions: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build the localized document; identity and workflow fields stay content-owned."""
    return build_search_document(
        content,
        fields=overlay_translation_fields(content.get("fields") or {}, translation_fields),
        definitions=definitions,
    )


def content_to_dict(content: Content) -> dict[str, Any]:
    return {
        "id": content.id,
        "content_type_id": content.content_type_id,
        "slug": content.slug,
        "status": content.status,
        "version": content.version,
        "fields": content.fields or {},
        "meta": content.meta,
        "published_at": _iso(content.published_at),
        "publish_at": _iso(normalize_datetime_to_utc(content.publish_at)),
        "unpublish_at": _iso(normalize_datetime_to_utc(content.unpublish_at)),
        "created_at": _iso(content.created_at),
        "updated_at": _iso(content.updated_at),
        "tenant_id": content.tenant_id,
        "created_by": content.created_by,
        "updated_by": content.updated_by,
    }


async def list_all_locales(session: AsyncSession) -> list[Locale]:
    """Every locale row, including inactive ones that still own a search index."""
    result = await session.execute(
        select(Locale).order_by(Locale.is_default.desc(), Locale.code)
    )
    return list(result.scalars().all())


async def list_active_locales(session: AsyncSession) -> list[Locale]:
    result = await session.execute(
        select(Locale).where(Locale.is_active.is_(True)).order_by(Locale.is_default.desc(), Locale.code)
    )
    return list(result.scalars().all())


def choose_default_locale(locales: list[Locale]) -> Locale | None:
    """The explicit default among active locales; there is no locale guessing."""
    for locale in locales:
        if locale.is_default:
            return locale
    return None


async def resolve_search_locale(session: AsyncSession, locale_code: str | None) -> Locale | None:
    """Resolve the public search locale strictly among active database locales."""
    locales = await list_active_locales(session)
    if locale_code is None:
        return choose_default_locale(locales)
    return next((locale for locale in locales if locale.code == locale_code), None)


async def content_types_in_use(session: AsyncSession) -> list[str]:
    """Stored type names plus any legacy rows not represented in the type table."""
    names: set[str] = set()
    stored = await session.execute(select(ContentType.name))
    names.update(name for (name,) in stored.all() if name)
    used = await session.execute(select(Content.content_type_id).distinct())
    names.update(name for (name,) in used.all() if name)
    return sorted(names)


async def content_type_in_use(session: AsyncSession, name: str) -> bool:
    """Check both sources of content_types_in_use with indexed lookups."""
    stored = select(1).where(ContentType.name == name).exists()
    used = select(1).where(Content.content_type_id == name).exists()
    return bool(await session.scalar(select(stored | used)))


def _index_name_or_warn(content_type: str, locale_code: str) -> str | None:
    index_name = content_index_name(content_type, locale_code)
    if index_name is None:
        logger.warning(
            "Content skipped for search indexing: unsafe index name",
            content_type=content_type,
            locale=locale_code,
        )
    return index_name


def _documents_and_deletions(
    content: dict[str, Any],
    translations: list[tuple[ContentTranslation, Locale]],
    default_locale: Locale,
    active_locale_ids: set[str],
    sweep_locales: list[Locale] | None = None,
    definitions: list[dict[str, Any]] | None = None,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[str]]]:
    documents: dict[str, list[dict[str, Any]]] = defaultdict(list)
    deletions: dict[str, list[str]] = defaultdict(list)
    content_type = content["content_type_id"]

    default_index = _index_name_or_warn(content_type, default_locale.code)
    if default_index is not None:
        documents[default_index].append(build_search_document(content, definitions=definitions))

    published_locale_ids = set()
    for translation, locale in translations:
        if locale.id == default_locale.id:
            continue
        index_name = _index_name_or_warn(content_type, locale.code)
        if index_name is None:
            continue
        if locale.id in active_locale_ids and translation.status == "published":
            doc = build_translation_search_document(content, translation.fields or {}, definitions)
            doc["translation_id"] = translation.id
            doc["translation_version"] = translation.version
            documents[index_name].append(doc)
            published_locale_ids.add(locale.id)
        else:
            deletions[index_name].append(content["id"])

    # A deleted translation no longer appears in `translations`; its document is
    # still stale and must be removed from every existing locale that has no
    # published translation for this content. The sweep deliberately includes
    # inactive locales: otherwise a document deleted while the locale was off
    # would reappear when the locale is switched back on.
    for locale in sweep_locales or []:
        if locale.id == default_locale.id or locale.id in published_locale_ids:
            continue
        index_name = _index_name_or_warn(content_type, locale.code)
        if index_name is not None and content["id"] not in deletions[index_name]:
            deletions[index_name].append(content["id"])
    return documents, deletions


async def _write_documents_and_deletions(
    documents: dict[str, list[dict[str, Any]]],
    deletions: dict[str, list[str]],
    strict: bool = False,
) -> None:
    for index_name, batch in sorted(documents.items()):
        await index_content_batch(batch, index_name, strict=strict)
    for index_name, ids in sorted(deletions.items()):
        if ids:
            await delete_content_from_index(ids[0] if len(ids) == 1 else ids, index_name, strict=strict)


def _content_query():
    return select(Content).order_by(Content.id).options(
        selectinload(Content.translations).selectinload(ContentTranslation.locale)
    )


async def index_content_in_search_indexes(content_id: str) -> None:
    """Reindex one content item in the default locale and every relevant translation locale."""
    await index_content_group({content_id: None})


async def index_content_group(items: dict[str, str | None]) -> None:
    """Coalesce pending edits by ID, using current rows and translations."""
    documents = defaultdict(list)
    deletions = defaultdict(list)
    async with get_session_context() as session:
        rows = list(await session.scalars(_content_query().where(Content.id.in_(items))))
        all_locales = await list_all_locales(session)
        active_locales = [locale for locale in all_locales if locale.is_active]
        default_locale = choose_default_locale(active_locales)
        schemas = await _search_schemas(session) if rows and default_locale else {}

    for content_id in items.keys() - {row.id for row in rows}:
        if type_name := items[content_id]:
            for name in content_locale_index_names([type_name], all_locales):
                deletions[name].append(content_id)
    if default_locale:
        active_ids = {locale.id for locale in active_locales}
        for content in rows:
            batch, removals = _documents_and_deletions(
                content_to_dict(content),
                [(translation, translation.locale) for translation in content.translations],
                default_locale, active_ids, all_locales,
                definitions=schemas.get(content.content_type_id),
            )
            for name, entries in batch.items():
                documents[name].extend(entries)
            for name, ids in removals.items():
                deletions[name].extend(ids)

    await _write_documents_and_deletions(documents, deletions, strict=True)


async def delete_content_from_search_indexes(content_id: str, content_type_id: str) -> None:
    """Remove a content document from every locale index of its type."""
    async with get_session_context() as session:
        current_type = await session.scalar(select(Content.content_type_id).where(Content.id == content_id))
        result = await session.execute(select(Locale.code))
        locale_codes = [code for (code,) in result.all()]

    if current_type == content_type_id:
        # A delayed delete may refer to a restored document.
        await index_content_in_search_indexes(content_id)
        return

    index_names = {
        index_name
        for locale_code in locale_codes
        if (index_name := content_index_name(content_type_id, locale_code)) is not None
    }
    if not index_names:
        logger.warning(
            "Content search deletion skipped: no locale indexes could be derived",
            content_id=content_id,
            content_type=content_type_id,
        )
        return
    for index_name in sorted(index_names):
        await delete_content_from_index(content_id, index_name, strict=True)


def content_locale_index_names(type_names: list[str], locales: list[Locale]) -> list[str]:
    """Deduplicated safe per-type/per-locale index names for controlled operations."""
    resolved_names = set()
    for type_name in type_names:
        for locale in locales:
            index_name = content_index_name(type_name, locale.code)
            if index_name is None:
                logger.warning(
                    "Search index skipped: unsafe content type or locale name",
                    content_type=type_name,
                    locale=locale.code,
                )
                continue
            resolved_names.add(index_name)
    return sorted(resolved_names)


async def clear_locale_search_indexes(locale_code: str, type_names: list[str]) -> list[str]:
    """Clear every captured per-type index belonging to one locale.

    This is a controlled reconciliation path: unlike the public search path it
    may configure an index first, because an empty index is preferable to a
    stale one when a locale is deleted or rebuilt.
    """
    index_names = content_locale_index_names(type_names, [SimpleNamespace(code=locale_code)])
    if not index_names:
        return []
    await setup_content_indexes(index_names)
    for index_name in index_names:
        await clear_content_index(index_name)
    return index_names


async def handle_locale_search_reindex() -> None:
    """Propagate failure so the durable worker can retry it."""
    await reindex()


async def handle_deleted_locale_search_cleanup(locale_code: str, type_names: list[str]) -> None:
    async with get_session_context() as session:
        restored = await session.scalar(select(Locale.id).where(Locale.code == locale_code))
    if not restored:
        await clear_locale_search_indexes(locale_code, type_names)
    await reindex()


async def ensure_public_indexes(names: list[str]) -> None:
    """A cold reader must not reconfigure live indexes during a rebuild."""
    if await missing_public_indexes(names):
        async with rebuild_lease(None):
            missing = await missing_public_indexes(names)
            if missing:
                await setup_content_indexes(missing)


async def setup_content_indexes_from_database(content_type_id: str | None = None) -> list[str]:
    """Configure indexes for every active locale and every known content type."""
    async with get_session_context() as session:
        locales = await list_active_locales(session)
        if content_type_id:
            type_names = [content_type_id]
        else:
            type_names = await content_types_in_use(session)

    index_names = content_locale_index_names(type_names, locales)
    if index_names:
        async with rebuild_lease(content_type_id, configure_only=True) as acquired:
            if not acquired:
                logger.info("Search index setup delegated to the active writer or queue")
                return []
            await setup_content_indexes(index_names)
    return index_names


async def reindex(content_type_id: str | None = None, batch_size: int = 100) -> int:
    """Build one private generation and publish it only after all tasks succeed."""
    if batch_size < 1:
        raise ValueError("batch_size must be positive")
    async with rebuild_lease(content_type_id):
        async with get_session_context() as session:
            locales = await list_all_locales(session)
            active_locales = [locale for locale in locales if locale.is_active]
            default_locale = choose_default_locale(active_locales)
            type_names = [content_type_id] if content_type_id else await content_types_in_use(session)
            targets = content_locale_index_names(type_names, locales)

        if default_locale is None:
            logger.warning("Reindex skipped: no active default locale", content_type_id=content_type_id)
            return 0

        active_ids = {locale.id for locale in active_locales}
        query = _content_query().where(Content.content_type_id.in_(type_names)).limit(batch_size)
        cursor = None
        total = 0
        # Empty stages also reconcile inactive locales.
        checks = {name: IndexCheck() for name in targets}
        async with staged_indexes(checks, full=content_type_id is None) as stages:
            while True:
                page = query if cursor is None else query.where(Content.id > cursor)
                async with get_session_context() as session:
                    rows = list(await session.scalars(page))
                    if not rows:
                        break
                    # Loading the registry may seed a new database. Only read
                    # it once and only when there is content to rebuild.
                    if cursor is None:
                        schemas = await _search_schemas(session)

                documents = defaultdict(list)
                for content in rows:
                    entries, _ = _documents_and_deletions(
                        content_to_dict(content),
                        [(translation, translation.locale) for translation in content.translations],
                        default_locale, active_ids, [],
                        definitions=schemas.get(content.content_type_id),
                    )
                    for name, batch in entries.items():
                        checks[name].include(batch)
                        documents[stages[name]].extend(batch)
                # A concurrent edit, deletion or locale change has its own
                # transactional job behind this writer, even across pages.
                await _write_documents_and_deletions(documents, {}, strict=True)
                total += len(rows)
                cursor = rows[-1].id
                if len(rows) < batch_size:
                    break
                del rows, documents

    logger.info("Reindex completed", content_type_id=content_type_id, total=total)
    return total
