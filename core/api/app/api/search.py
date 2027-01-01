"""Search API endpoints"""

import asyncio
import re
from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from meilisearch.errors import MeilisearchError
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.analytics import record_search
from app.core.logging import get_logger
from app.core.search import (
    content_index_name,
    ensure_meilisearch,
    get_meilisearch,
    sanitize_index_component,
    search_content,
)
from app.db.core_models import Content
from app.db.models.translation import ContentTranslation, Locale
from app.db.session import get_session
from app.security.auth import (
    TokenData,
    get_current_user_optional,
    require_permission,
)
from app.services.search_indexer import (
    content_type_in_use,
    content_types_in_use,
    list_active_locales,
    resolve_search_locale,
)
from app.services.search_indexer import (
    ensure_public_indexes as setup_content_indexes,
)


async def require_search_enabled() -> None:
    if not get_settings().search_enabled:
        raise HTTPException(503, "Search is disabled")


router = APIRouter(dependencies=[Depends(require_search_enabled)])
logger = get_logger(__name__)

SORT_PATTERN = re.compile(r"[a-z_]+:(asc|desc)")
SORTABLE_FIELDS = {"published_at", "created_at", "updated_at"}
CONTENT_TYPE_PATTERN = re.compile(r"[a-z][a-z0-9_]*")
CONTENT_TYPE_MAX_LENGTH = 100


# The SDK has a per-call socket timeout. Bound the whole request as well:
# cold setup and multi-index searches can issue several consecutive calls.
SEARCH_DEADLINE_SECONDS = 10


@asynccontextmanager
async def search_request(session: AsyncSession):
    # These are read-only endpoints. Release the connection while waiting for
    # Meilisearch. The session keeps locale attributes on commit and reads
    # fresh publication versions in a new transaction after the search.
    await session.commit()
    try:
        async with asyncio.timeout(SEARCH_DEADLINE_SECONDS):
            yield
    except (MeilisearchError, RuntimeError, TimeoutError, ConnectionError) as exc:
        logger.warning("Search unavailable", error=type(exc).__name__)
        raise HTTPException(503, "Search service unavailable") from None
    except Exception as exc:
        logger.error("Search request failed", error=type(exc).__name__)
        raise HTTPException(500, "Search request failed") from None


def quote_filter_value(value: str) -> str:
    """Quote a user-supplied value for a Meilisearch filter expression."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


class SearchHit(BaseModel):
    """Schema for a search hit"""
    id: str
    content_type_id: str
    slug: str
    title: str | None = None
    excerpt: str | None = None
    author: str | None = None
    tags: list[str] | None = None
    status: str
    published_at: str | None = None
    _formatted: dict | None = None  # Highlighted fields


class SearchResponse(BaseModel):
    """Schema for search response"""
    hits: list[dict]
    query: str
    total: int
    limit: int
    offset: int
    processing_time_ms: int


async def search_index_targets(
    session: AsyncSession,
    locale_code: str | None,
    content_type: str | None,
) -> tuple[Locale, list[str]]:
    """Resolve and validate the exact same-locale indexes for a public search."""
    locale = await resolve_search_locale(session, locale_code)
    if locale is None:
        detail = (
            "No active default locale configured"
            if locale_code is None
            else f"Unknown or inactive locale '{locale_code}'"
        )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)

    if content_type is not None and (
        len(content_type) > CONTENT_TYPE_MAX_LENGTH
        or not CONTENT_TYPE_PATTERN.fullmatch(content_type)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="content_type must be a valid machine name of at most 100 characters",
        )

    if content_type is None:
        type_names = await content_types_in_use(session)
    else:
        if not await content_type_in_use(session, content_type):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown content type '{content_type}'",
            )
        type_names = [content_type]

    index_names = []
    for type_name in type_names:
        index_name = content_index_name(type_name, locale.code)
        if index_name is None:
            if content_type:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="content_type or locale cannot form a safe search index name",
                )
            logger.warning(
                "Search index skipped: unsafe content type or locale name",
                content_type=type_name,
                locale=locale.code,
            )
            continue
        index_names.append(index_name)
    return locale, sorted(set(index_names))


async def public_hits(session: AsyncSession, locale: Locale, hits: list[dict]) -> list[dict]:
    """Meilisearch can lag behind a committed unpublish, rename or deletion.

    One DB query per page, including the current translation in this locale.
    Migration 017 schedules a rebuild for unversioned pre-upgrade indexes.
    """
    ids = {h["id"] for h in hits if isinstance(h.get("id"), str)}
    if not ids:
        return []
    query = select(Content.id, Content.content_type_id, Content.slug, Content.version).where(
        Content.id.in_(ids), Content.status == "published"
    )
    if not locale.is_default:
        query = query.join(ContentTranslation, ContentTranslation.content_id == Content.id).where(
            ContentTranslation.locale_id == locale.id, ContentTranslation.status == "published"
        ).add_columns(ContentTranslation.id, ContentTranslation.version)
    live = {row[0]: row for row in await session.execute(query)}
    visible = []
    for hit in hits:
        current = live.get(hit.get("id"))
        if not current or (hit.get("content_type_id"), hit.get("slug")) != (current[1], current[2]):
            continue
        if hit.get("status") != "published" or hit.get("source_version") != current[3]:
            continue
        if locale.is_default:
            if hit.get("translation_id"):
                continue
        elif (
            hit.get("translation_id"), hit.get("translation_version")
        ) != (current[4], current[5]):
            continue
        visible.append(hit)
    return visible


def can_read_draft_search(current_user: TokenData | None) -> bool:
    return current_user is not None and current_user.can("search:read")


@router.get("", response_model=SearchResponse)
async def search(
    q: str = Query(..., min_length=1, description="Search query"),
    content_type: str | None = Query(None, description="Filter by content type"),
    locale: str | None = Query(None, description="Active locale code; defaults to the default locale"),
    status_filter: str | None = Query(None, alias="status", description="Filter by status (draft/published)"),
    author: str | None = Query(None, description="Filter by author"),
    tags: str | None = Query(None, description="Filter by tags (comma-separated)"),
    sort: str | None = Query(None, description="Sort field (e.g., published_at:desc)"),
    semantic_ratio: float | None = Query(
        None,
        ge=0.0,
        le=1.0,
        description="Hybrid search: 1.0 = fully semantic, 0.0 = keywords only. Requires content_type",
    ),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: TokenData | None = Depends(get_current_user_optional),
    session: AsyncSession = Depends(get_session),
    request: Request = None,
) -> SearchResponse:
    """
    Full-text search across content in exactly one locale.

    Supports filtering by content type, status, author, and tags.
    Results include highlighted matches in title, excerpt, and body.
    """
    # Only principals with draft search permissions see unpublished matches
    can_see_drafts = can_read_draft_search(current_user)
    if not can_see_drafts:
        status_filter = "published"
    elif status_filter is not None and status_filter not in ("draft", "published"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="status must be 'draft' or 'published'",
        )

    target_locale, index_names = await search_index_targets(session, locale, content_type)

    hybrid = None
    if semantic_ratio is not None and semantic_ratio > 0:
        settings = get_settings()
        if not settings.search_semantic_enabled:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Semantic search is not enabled on this server",
            )
        # Hybrid scores are only comparable inside one index; merging hits
        # across content types would mix incompatible ranking scales.
        if len(index_names) != 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="semantic_ratio requires exactly one content type: pass content_type",
            )
        hybrid = {
            "embedder": settings.search_semantic_embedder,
            "semanticRatio": semantic_ratio,
        }

    filters = []
    if content_type:
        filters.append(f"content_type_id = {quote_filter_value(content_type)}")
    if status_filter:
        filters.append(f"status = {quote_filter_value(status_filter)}")
    if author:
        filters.append(f"author = {quote_filter_value(author)}")
    if tags:
        tag_filters = " OR ".join(
            f"tags = {quote_filter_value(t.strip())}" for t in tags.split(",") if t.strip()
        )
        if tag_filters:
            filters.append(f"({tag_filters})")

    filter_str = " AND ".join(filters) if filters else None

    sort_list = None
    if sort:
        if not SORT_PATTERN.fullmatch(sort):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="sort must look like 'field:asc' or 'field:desc'",
            )
        field = sort.rsplit(":", 1)[0]
        if field not in SORTABLE_FIELDS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="sort field must be one of: created_at, published_at, updated_at",
            )
        sort_list = [sort]

    async with search_request(session):
        await setup_content_indexes(index_names)
        results = await search_content(
            query=q,
            index_names=index_names,
            filters=filter_str,
            sort=sort_list,
            limit=limit,
            offset=offset,
            hybrid=hybrid,
        )

    total = results.get("estimatedTotalHits", 0)
    hits = results.get("hits", [])
    if not can_see_drafts:
        visible = await public_hits(session, target_locale, hits)
        total = max(0, total - (len(hits) - len(visible)))
        hits = visible
    # what visitors look for (first page only; editors searching the admin are not visitors)
    if (
        not can_see_drafts
        and offset == 0
        and request is not None
        and request.headers.get("dnt") != "1"
        and request.headers.get("sec-gpc") != "1"
    ):
        record_search(
            locale=target_locale.code,
            query=q,
            results=total,
            ip=request.client.host if request.client else "",
            user_agent=request.headers.get("user-agent", ""),
        )

    return SearchResponse(
        hits=hits,
        query=q,
        total=total,
        limit=limit,
        offset=offset,
        processing_time_ms=results.get("processingTimeMs", 0),
    )


@router.get("/suggest")
async def suggest(
    q: str = Query(..., min_length=1, description="Search query for suggestions"),
    locale: str | None = Query(None, description="Active locale code; defaults to the default locale"),
    limit: int = Query(5, ge=1, le=20),
    current_user: TokenData | None = Depends(get_current_user_optional),
    session: AsyncSession = Depends(get_session),
) -> list[dict]:
    """
    Get search suggestions based on partial query.

    Returns titles and slugs that match the query prefix.
    """
    target_locale, index_names = await search_index_targets(session, locale, None)
    async with search_request(session):
        # Only search published content for suggestions
        await setup_content_indexes(index_names)
        results = await search_content(
            query=q,
            index_names=index_names,
            filters='status = "published"',
            limit=limit,
            offset=0,
        )

    suggestions = []
    for hit in await public_hits(session, target_locale, results.get("hits", [])):
        suggestions.append({
            "title": hit.get("title"),
            "slug": hit.get("slug"),
            "content_type": hit.get("content_type_id"),
        })

    return suggestions


def _stat_value(stats: Any, camel_name: str, default: Any) -> Any:
    snake_name = re.sub(r"(?<!^)(?=[A-Z])", "_", camel_name).lower()
    if isinstance(stats, dict):
        return stats.get(camel_name, stats.get(snake_name, default))
    if hasattr(stats, "get"):
        try:
            return stats.get(camel_name, stats.get(snake_name, default))
        except Exception:  # noqa: BLE001 - fall through to attribute access
            pass
    return getattr(stats, camel_name, getattr(stats, snake_name, default))


def _index_uid(raw_index: Any) -> str | None:
    if isinstance(raw_index, dict):
        return raw_index.get("uid")
    return getattr(raw_index, "uid", None)


@router.get("/stats")
async def search_stats(
    current_user: TokenData = Depends(require_permission("search:stats")),
    session: AsyncSession = Depends(get_session),
) -> dict:
    """Get search index statistics"""
    locales = await list_active_locales(session)
    locale_parts = {
        sanitized
        for locale in locales
        if (sanitized := sanitize_index_component(locale.code)) is not None
    }

    async with search_request(session):
        await ensure_meilisearch()
        client = get_meilisearch()
        raw_indexes = await asyncio.to_thread(client.get_indexes, {"limit": 1000})
        index_items = raw_indexes.get("results", []) if isinstance(raw_indexes, dict) else raw_indexes
        per_index = {}
        total_documents = 0
        any_indexing = False
        for raw_index in index_items:
            uid = _index_uid(raw_index)
            if not uid or uid == "content" or not any(uid.endswith(f"_{part}") for part in locale_parts):
                continue
            stats = await asyncio.to_thread(client.index(uid).get_stats)
            documents = _stat_value(stats, "numberOfDocuments", 0)
            indexing = bool(_stat_value(stats, "isIndexing", False))
            per_index[uid] = {"documents": documents, "indexing": indexing}
            total_documents += documents
            any_indexing = any_indexing or indexing

        media_index = client.index("media")
        media_stats = await asyncio.to_thread(media_index.get_stats)

        return {
            "content": {
                "documents": total_documents,
                "indexing": any_indexing,
                "indexes": per_index,
            },
            "media": {
                "documents": _stat_value(media_stats, "numberOfDocuments", 0),
                "indexing": bool(_stat_value(media_stats, "isIndexing", False)),
            },
        }
