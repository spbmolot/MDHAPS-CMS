"""Meilisearch client for full-text search"""

import asyncio
import re
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from meilisearch.client import Client
from meilisearch.errors import MeilisearchApiError
from meilisearch.index import Index

from app.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Global Meilisearch client
_meili_client: Client | None = None
# Kept so a Meilisearch that starts after the API is picked up without a restart
_settings: Settings | None = None
_next_attempt = 0.0
RECONNECT_SECONDS = 30
TIMEOUT_SECONDS = 5

_INDEX_CHARS = re.compile(r"[^a-z0-9_-]+")
_configured_client: Client | None = None
_configured_content_indexes: set[str] = set()
_readable_content_indexes: set[str] = set()

# Set by the durable writer. Check at admission, after any slow setup or
# embedding work. The SDK itself runs on a thread without a DB connection.
write_guard: ContextVar[Callable[[], Awaitable[None]] | None] = ContextVar(
    "search_write_guard", default=None
)


async def _submit(method, *args, **kwargs):
    guard = write_guard.get()
    if guard is not None:
        await guard()
    return await asyncio.to_thread(method, *args, **kwargs)


def sanitize_index_component(value: str) -> str | None:
    """Lower-case and constrain one index-name component to [a-z0-9_-]."""
    sanitized = _INDEX_CHARS.sub("-", value.lower()).strip("-")
    return sanitized or None


def content_index_name(content_type: str, locale: str) -> str | None:
    """Name of the per-type/per-locale content index, or None for unsafe input."""
    type_part = sanitize_index_component(content_type)
    locale_part = sanitize_index_component(locale)
    if not type_part or not locale_part:
        return None
    return f"{type_part}_{locale_part}"


def _reset_configured_indexes(client: Client | None = None) -> None:
    global _configured_client
    _configured_client = client
    _configured_content_indexes.clear()
    _readable_content_indexes.clear()


async def init_meilisearch(settings: Settings) -> None:
    """Initialize Meilisearch client and indexes"""
    global _meili_client, _settings, _next_attempt

    if not settings.search_enabled:
        raise RuntimeError("Search is disabled (SEARCH_ENABLED=false)")
    _settings = settings
    _next_attempt = time.monotonic() + RECONNECT_SECONDS
    _meili_client = Client(
        settings.meilisearch_url, settings.meilisearch_master_key, timeout=TIMEOUT_SECONDS
    )

    # Test connection
    try:
        health = await asyncio.to_thread(_meili_client.health)
        logger.info("Meilisearch connected", status=health.get("status"))
    except Exception as e:
        logger.error("Failed to connect to Meilisearch", error=type(e).__name__)
        _meili_client = None  # so callers see "not initialized" instead of timing out
        raise

    _reset_configured_indexes(_meili_client)
    await setup_media_index()

    logger.info("Meilisearch initialized")


async def ensure_meilisearch() -> bool:
    """Connect if Meilisearch was down at startup; retried at most every 30 seconds."""
    if _meili_client is not None:
        return True
    if _settings is None or time.monotonic() < _next_attempt:
        return False
    try:
        await init_meilisearch(_settings)
    except Exception:  # noqa: BLE001 - still down, init_meilisearch logged it
        return False
    return True


async def close_meilisearch() -> None:
    """Close Meilisearch client"""
    global _meili_client, _settings
    _meili_client = None
    _settings = None
    _reset_configured_indexes()
    logger.info("Meilisearch client closed")


def get_meilisearch() -> Client:
    """Get Meilisearch client instance"""
    if _meili_client is None:
        raise RuntimeError("Meilisearch client not initialized. Call init_meilisearch() first.")
    return _meili_client


def get_content_index(index_name: str) -> Index:
    """Get a content search index by its exact per-locale name."""
    client = get_meilisearch()
    return client.index(index_name)


def get_media_index() -> Index:
    """Get media search index"""
    client = get_meilisearch()
    return client.index("media")


# Rendered per document by Meilisearch into the text that gets embedded.
# Kept short on purpose: embedding models truncate long inputs, so the body
# is capped and the title/excerpt carry most of the weight.
EMBEDDING_DOCUMENT_TEMPLATE = (
    "{{doc.title}}. {{doc.excerpt}}. {{doc.body|truncatewords: 200}}"
    # Meili 1.13 validates the template with nil fields. The join filter
    # rejects nil even inside an if, whereas a loop also handles empty tags.
    "{% if doc.tags %} Tags:{% for tag in doc.tags %} {{tag}}{% endfor %}.{% endif %}"
)


def _runtime_settings() -> Settings:
    """Settings the client was initialized with, or fresh ones in tests/scripts."""
    if _settings is not None:
        return _settings
    from app.config import get_settings

    return get_settings()


def embedders_settings(settings: Settings) -> dict[str, Any]:
    """Use Meili's REST adapter for OpenAI-compatible endpoints and custom models."""
    embedder: dict[str, Any] = {
        "documentTemplate": EMBEDDING_DOCUMENT_TEMPLATE,
        "documentTemplateMaxBytes": 4096,
    }
    if settings.search_semantic_dimensions is not None:
        embedder["dimensions"] = settings.search_semantic_dimensions
    if settings.search_semantic_provider == "openai":
        key = settings.search_semantic_openai_api_key
        embedder.update({
            "source": "rest",
            "url": f"{settings.search_semantic_openai_base_url.rstrip('/')}/embeddings",
            "request": {"model": settings.search_semantic_model, "input": "{{text}}"},
            "response": {"data": [{"embedding": "{{embedding}}"}]},
            # Explicit null clears any secret previously configured on this index.
            "apiKey": key.get_secret_value() if key else None,
        })
    else:
        embedder.update({
            "source": "ollama",
            "url": f"{settings.search_semantic_ollama_url.rstrip('/')}/api/embeddings",
            "model": settings.search_semantic_model,
        })
    return {settings.search_semantic_embedder: embedder}


def content_index_settings(settings: Settings | None = None) -> dict[str, Any]:
    """
    Shared settings for every per-type/per-locale content index.

    Ranking rules (in order of priority):
    1. words - number of query words found
    2. typo - number of typos
    3. proximity - proximity of query words
    4. attribute - field ranking (title > body)
    5. sort - custom sort (published_at desc)
    6. exactness - exact match ranking

    When semantic search is enabled the embedders key is added; one shared
    multilingual model covers every per-locale index. Existing indexes pick
    the change up on API restart or a full reindex (see setup_content_index).
    """
    if settings is None:
        settings = _runtime_settings()
    index_settings: dict[str, Any] = {
        # Searchable attributes (order matters for ranking)
        "searchableAttributes": [
            "title",
            "slug",
            "excerpt",
            "body",
            "author",
            "tags",
            "category",
        ],
        # Filterable attributes
        "filterableAttributes": [
            "content_type_id",
            "status",
            "published_at",
            "tenant_id",
            "author",
            "tags",
            "category",
        ],
        # Sortable attributes
        "sortableAttributes": ["published_at", "created_at", "updated_at"],
        # Ranking rules (order matters)
        "rankingRules": [
            "words",
            "typo",
            "proximity",
            "attribute",
            "sort",
            "exactness",
        ],
        # Display attributes
        "displayedAttributes": [
            "id",
            "content_type_id",
            "slug",
            "title",
            "excerpt",
            "author",
            "tags",
            "category",
            "status",
            "published_at",
            "source_version",
            "translation_id",
            "translation_version",
        ],
        # Typo tolerance
        "typoTolerance": {
            "enabled": True,
            "minWordSizeForTypos": {"oneTypo": 4, "twoTypos": 8},
        },
        # Pagination
        "pagination": {"maxTotalHits": 1000},
    }
    if settings.search_semantic_enabled:
        index_settings["embedders"] = embedders_settings(settings)
    return index_settings


def _stale_embedders(index: Index, wanted: dict[str, Any]) -> dict[str, None]:
    """PATCH preserves omitted settings, even after opting out of remote embeddings.

    Read the raw settings because the pinned Python SDK treats REST and Ollama
    embedders as user-provided models. Only remove entries using our template.
    """
    try:
        existing = index.http.get(f"indexes/{index.uid}/settings").get("embedders") or {}
    except MeilisearchApiError as exc:
        if exc.code == "index_not_found":
            return {}
        raise
    return {
        name: None for name, config in existing.items()
        if name not in wanted and config.get("documentTemplate") == EMBEDDING_DOCUMENT_TEMPLATE
    }


async def _confirm(client: Client, task: Any, operation: str, *, timeout_ms: int = 60_000) -> None:
    """A task UID only confirms admission to Meilisearch's queue."""
    result = await asyncio.to_thread(client.wait_for_task, task.task_uid, timeout_ms)
    if result.status != "succeeded":
        # Sweeps include inactive locales whose indexes may never have existed.
        # Only a confirmed missing index satisfies a deletion, never an insert.
        error = getattr(result, "error", None)
        code = error.get("code") if isinstance(error, dict) else getattr(error, "code", None)
        if operation == "deletion" and result.status == "failed" and code == "index_not_found":
            return
        raise RuntimeError(f"Meilisearch {operation} failed (task {task.task_uid})")


async def setup_content_index(index_name: str) -> None:
    """Create or configure one per-locale content index."""
    await ensure_meilisearch()
    client = get_meilisearch()
    if client is not _configured_client:
        _reset_configured_indexes(client)
    if index_name in _configured_content_indexes:
        return

    try:
        index = client.index(index_name)
        options = content_index_settings()
        stale = await asyncio.to_thread(_stale_embedders, index, options.get("embedders", {}))
        if stale:
            options.setdefault("embedders", {}).update(stale)
        task = await _submit(index.update_settings, options)
        await _confirm(client, task, "configuration")
        _configured_content_indexes.add(index_name)
        logger.info("Content index configured", index=index_name)
    except Exception as e:
        logger.error("Failed to setup content index", index=index_name, error=type(e).__name__)
        if _runtime_settings().search_semantic_enabled:
            raise RuntimeError("Meilisearch embedder configuration failed") from None
        raise


async def setup_content_indexes(index_names: list[str] | set[str] | tuple[str, ...]) -> None:
    """Create or configure all requested content indexes with the shared settings."""
    for index_name in sorted(set(index_names)):
        await setup_content_index(index_name)


# Live content indexes always contain an underscore. A fresh generation
# never reuses names that may still receive requests from a dead process.
_STAGE = re.compile(r"mdhaps-stage-[0-9a-f]{32}-[0-9]+")


@dataclass
class IndexCheck:
    """Keep only one document identity and its versions per target."""

    count: int = 0
    sample: dict[str, Any] | None = None

    def include(self, documents: list[dict[str, Any]]) -> None:
        self.count += len(documents)
        if documents:
            fields = ("id", "source_version", "translation_id", "translation_version")
            self.sample = {key: documents[-1].get(key) for key in fields}


async def _verify_indexes(client: Client, expected: dict[str, IndexCheck]) -> None:
    for name, check in expected.items():
        index = client.index(name)
        stats = await asyncio.to_thread(index.get_stats)
        if stats.number_of_documents != check.count:
            raise RuntimeError(f"Unexpected document count in {name}")
        if check.sample:
            document = await asyncio.to_thread(
                index.get_document, check.sample["id"], {"fields": list(check.sample)}
            )
            if any(getattr(document, key, None) != value for key, value in check.sample.items()):
                raise RuntimeError(f"Unexpected document version in {name}")


async def _remove_stages(client: Client, names: list[str]) -> None:
    for name in names:
        _configured_content_indexes.discard(name)
        try:
            task = await _submit(client.delete_index, name)
            await _confirm(client, task, "deletion")
        except MeilisearchApiError as exc:
            if exc.code != "index_not_found":
                raise


async def _list_indexes(client: Client) -> set[str]:
    names = set()
    offset = 0
    while True:
        page = await asyncio.to_thread(client.get_indexes, {"limit": 100, "offset": offset})
        names.update(idx.uid for idx in page["results"])
        offset += len(page["results"])
        if not page["results"] or offset >= page["total"]:
            return names


async def missing_public_indexes(names: list[str]) -> set[str]:
    """Discover existing live indexes without changing their settings on a read."""
    await ensure_meilisearch()
    client = get_meilisearch()
    if client is not _configured_client:
        _reset_configured_indexes(client)
    unknown = set(names) - _configured_content_indexes - _readable_content_indexes
    if not unknown:
        return set()
    existing = await _list_indexes(client)
    _readable_content_indexes.update(unknown & existing)
    return unknown - existing


@asynccontextmanager
async def staged_indexes(
    targets: dict[str, IndexCheck], *, full: bool
) -> AsyncIterator[dict[str, str]]:
    """Publish all locale/type pairs in one swap, including empty indexes."""
    if write_guard.get() is None:
        raise RuntimeError("Index replacement requires the search writer lease")
    await ensure_meilisearch()
    client = get_meilisearch()
    existing = await _list_indexes(client)
    prior = sorted(name for name in existing if _STAGE.fullmatch(name))
    # A swap needs both sides to exist. Never reconfigure serving indexes
    # before their replacements have passed verification.
    missing = set(targets) - existing
    _configured_content_indexes.difference_update(missing)
    await setup_content_indexes(missing)
    run = uuid4().hex
    stages = {name: f"mdhaps-stage-{run}-{i}" for i, name in enumerate(targets)}
    temporary = list(stages.values())
    uncertain = False
    verified = False
    try:
        await setup_content_indexes(temporary)
        yield stages
        if stages:
            await _verify_indexes(client, {stage: targets[name] for name, stage in stages.items()})
            pairs = [{"indexes": [name, stage]} for name, stage in stages.items()]
            uncertain = True
            task = await _submit(client.swap_indexes, pairs)
            await _confirm(client, task, "swap")
            try:
                await _verify_indexes(client, targets)
                _configured_content_indexes.update(targets)
                uncertain = False
                verified = True
            except (Exception, asyncio.CancelledError):
                # No other writer can have applied edits while our lease is
                # valid. _submit refuses a late rollback after a takeover.
                reverse = await _submit(client.swap_indexes, pairs)
                await _confirm(client, reverse, "rollback")
                uncertain = False
                logger.warning("Search index swap rolled back", indexes=len(stages))
                raise
    finally:
        # A timeout does not reveal which side now holds the old generation.
        # Keep both until a subsequent replacement has passed its live check.
        _configured_content_indexes.difference_update(temporary)
        if not uncertain:
            await _remove_stages(client, temporary)
        # An earlier generation may cover types outside a --type rebuild.
        if verified and full:
            await _remove_stages(client, prior)


async def setup_media_index() -> None:
    """Setup media index with ranking rules"""
    client = get_meilisearch()

    try:
        index = client.index("media")

        await asyncio.to_thread(
            index.update_settings, {
                "searchableAttributes": ["filename", "alt_text", "caption", "folder"],
                "filterableAttributes": ["mime_type", "folder", "uploaded_by"],
                "sortableAttributes": ["created_at", "size"],
                "rankingRules": ["words", "typo", "proximity", "attribute", "sort", "exactness"],
                "displayedAttributes": [
                    "id",
                    "filename",
                    "url",
                    "mime_type",
                    "size",
                    "alt_text",
                    "width",
                    "height",
                ],
            }
        )

        logger.info("Media index configured", index="media")

    except Exception as e:
        logger.error("Failed to setup media index", error=type(e).__name__)
        raise


async def index_content(content: dict[str, Any], index_name: str, strict: bool = False) -> None:
    """
    Index or update one content document in one per-locale index.

    Args:
        content: Content document with flattened fields
        index_name: Exact target index ({type}_{locale})
    """
    try:
        await setup_content_index(index_name)
        index = get_content_index(index_name)
        # Explicit key: Meilisearch can't infer it (id, tenant_id, content_type_id)
        task = await _submit(index.add_documents, [content], primary_key="id")
        if strict:
            await _confirm(get_meilisearch(), task, "indexing")
        logger.debug("Indexed content", content_id=content.get("id"), index=index_name)
    except Exception as e:
        logger.error(
            "Failed to index content",
            content_id=content.get("id"),
            index=index_name,
            error=type(e).__name__,
        )
        if strict:
            raise


async def index_content_batch(
    contents: list[dict[str, Any]], index_name: str, strict: bool = False
) -> None:
    """Index multiple content documents in one per-locale index."""
    if not contents:
        return

    try:
        await setup_content_index(index_name)
        index = get_content_index(index_name)
        task = await _submit(index.add_documents, contents, primary_key="id")
        if strict:
            # Slow language analysers can outlive a minute. Only private
            # rebuilds have a longer budget, never the live write path.
            if _STAGE.fullmatch(index_name):
                timeout_ms = _runtime_settings().meilisearch_reindex_timeout_seconds * 1000
                await _confirm(get_meilisearch(), task, "indexing", timeout_ms=timeout_ms)
            else:
                await _confirm(get_meilisearch(), task, "indexing")
        logger.info("Indexed content documents", count=len(contents), index=index_name)
    except Exception as e:
        logger.error(
            "Failed to batch index content",
            count=len(contents),
            index=index_name,
            error=type(e).__name__,
        )
        if strict:
            raise


async def delete_content_from_index(content_id: str | list[str], index_name: str, strict: bool = False) -> None:
    """Delete one or more content items from one per-locale search index."""
    await ensure_meilisearch()
    try:
        index = get_content_index(index_name)
        method = index.delete_documents if isinstance(content_id, list) else index.delete_document
        task = await _submit(method, content_id)
        if strict:
            await _confirm(get_meilisearch(), task, "deletion")
        logger.debug("Deleted content from index", content_id=content_id, index=index_name)
    except Exception as e:
        logger.error(
            "Failed to delete content from index",
            content_id=content_id,
            index=index_name,
            error=type(e).__name__,
        )
        if strict:
            raise


def _search_params(
    filters: str | None,
    sort: list[str] | None,
    limit: int,
    offset: int,
    hybrid: dict[str, Any] | None = None,
) -> dict[str, Any]:
    params: dict[str, Any] = {
        "limit": limit,
        "offset": offset,
        "attributesToHighlight": ["title", "excerpt", "body"],
        # a snippet around the match instead of the whole text
        "attributesToCrop": ["body"],
        "cropLength": 40,
        "highlightPreTag": "<mark>",
        "highlightPostTag": "</mark>",
    }
    if filters:
        params["filter"] = filters
    if sort:
        params["sort"] = sort
    if hybrid:
        params["hybrid"] = hybrid
    return params


def _search_result_value(result: dict[str, Any], camel_name: str, default: Any) -> Any:
    """Read Meilisearch JSON whether a test double uses camelCase or snake_case."""
    snake_name = re.sub(r"(?<!^)(?=[A-Z])", "_", camel_name).lower()
    return result.get(camel_name, result.get(snake_name, default))


def _merge_multi_index_results(
    raw_results: list[dict[str, Any]],
    limit: int,
    offset: int,
    sort: list[str] | None = None,
) -> dict[str, Any]:
    hits: list[dict[str, Any]] = []
    total = 0
    processing_time = 0
    for result in raw_results:
        result_hits = result.get("hits", [])
        hits.extend(result_hits)
        total += _search_result_value(result, "estimatedTotalHits", 0)
        processing_time = max(
            processing_time,
            _search_result_value(result, "processingTimeMs", 0),
        )

    if sort:
        field, direction = sort[0].split(":", 1)
        reverse = direction == "desc"
        if reverse:
            hits.sort(
                key=lambda hit: (hit.get(field) is not None, hit.get(field)),
                reverse=True,
            )
        else:
            hits.sort(key=lambda hit: (hit.get(field) is None, hit.get(field)))
    else:
        hits.sort(key=lambda hit: hit.get("_rankingScore") or 0, reverse=True)
    return {
        "hits": hits[offset : offset + limit],
        "estimatedTotalHits": total,
        "processingTimeMs": processing_time,
        "limit": limit,
        "offset": offset,
    }


async def search_content(
    query: str,
    index_names: list[str],
    filters: str | None = None,
    sort: list[str] | None = None,
    limit: int = 20,
    offset: int = 0,
    hybrid: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Search content in one or more indexes of the same locale with Meilisearch.

    Args:
        query: Search query
        index_names: Exact target indexes; callers must not mix locales
        filters: Filter expression (e.g., "status = published AND category = tech")
        sort: Sort expressions (e.g., ["published_at:desc"])
        limit: Number of results
        offset: Offset for pagination
        hybrid: Hybrid search config ({"embedder": ..., "semanticRatio": ...});
            only valid for a single index: semantic/keyword scores cannot be
            merged meaningfully across different embedder-configured indexes

    Returns:
        Search results with hits, total, and processing time
    """
    await ensure_meilisearch()
    client = get_meilisearch()
    if not index_names:
        return {"hits": [], "estimatedTotalHits": 0, "processingTimeMs": 0, "limit": limit, "offset": offset}
    if hybrid and len(index_names) > 1:
        raise ValueError("hybrid search requires exactly one search index")

    try:
        if len(index_names) == 1:
            results = await asyncio.to_thread(client.index(index_names[0]).search,
                query,
                _search_params(filters, sort, limit, offset, hybrid),
            )
        else:
            # meilisearch-python 0.31 has multi-search but not federated search.
            # Fetch enough hits per type and merge by _rankingScore as a safe
            # approximation; every index in this call is already same-locale.
            per_index_limit = min(1000, offset + limit)
            queries = []
            for index_name in index_names:
                params = _search_params(filters, sort, per_index_limit, 0)
                params["showRankingScore"] = True
                queries.append({"indexUid": index_name, "q": query, **params})

            if hasattr(client, "multi_search"):
                response = await asyncio.to_thread(client.multi_search, queries)
                raw_results = response.get("results", [])
            else:
                raw_results = [
                    await asyncio.to_thread(client.index(query_spec["indexUid"]).search,
                        query,
                        {key: value for key, value in query_spec.items() if key not in {"indexUid", "q"}},
                    )
                    for query_spec in queries
                ]
            results = _merge_multi_index_results(raw_results, limit, offset, sort)

        logger.debug(
            "Search completed",
            indexes=index_names,
            hits=results.get("estimatedTotalHits", 0),
            time_ms=results.get("processingTimeMs", 0),
        )

        return results

    except Exception as e:
        if hybrid:
            logger.error("Hybrid search failed", indexes=index_names, error=type(e).__name__)
            raise RuntimeError("Hybrid search unavailable") from None
        logger.error("Search failed", indexes=index_names, error=type(e).__name__)
        raise


async def clear_content_index(index_name: str) -> None:
    """Clear all documents from one content index"""
    try:
        index = get_content_index(index_name)
        task = await _submit(index.delete_all_documents)
        await _confirm(get_meilisearch(), task, "clearing")
        logger.info("Cleared content index", index=index_name)
    except Exception as e:
        logger.error("Failed to clear content index", index=index_name, error=type(e).__name__)
        raise
