"""Redis client for caching and pub/sub"""

import json
from typing import Any

from redis.asyncio import Redis, ConnectionPool

from app.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Global Redis clients
_redis_client: Redis | None = None
_redis_pubsub_client: Redis | None = None
_connection_pool: ConnectionPool | None = None


async def init_redis(settings: Settings) -> None:
    """Initialize Redis connection pool and clients"""
    global _redis_client, _redis_pubsub_client, _connection_pool

    # Parse Redis URL
    _connection_pool = ConnectionPool.from_url(
        settings.redis_url,
        max_connections=50,
        decode_responses=True,
        # An unreachable Redis must not hang requests (no read timeout: pub/sub waits)
        socket_connect_timeout=2,
    )

    _redis_client = Redis(connection_pool=_connection_pool)
    _redis_pubsub_client = Redis(connection_pool=_connection_pool)

    # Test connection
    try:
        await _redis_client.ping()
        logger.info("Redis connected successfully")
    except Exception as e:
        logger.error("Failed to connect to Redis", error=type(e).__name__)
        raise


async def close_redis() -> None:
    """Close Redis connections"""
    global _redis_client, _redis_pubsub_client, _connection_pool

    if _redis_client:
        await _redis_client.aclose()
        _redis_client = None

    if _redis_pubsub_client:
        await _redis_pubsub_client.aclose()
        _redis_pubsub_client = None

    if _connection_pool:
        await _connection_pool.disconnect()
        _connection_pool = None

    logger.info("Redis connections closed")


def get_redis() -> Redis:
    """Get Redis client instance"""
    if _redis_client is None:
        raise RuntimeError("Redis client not initialized. Call init_redis() first.")
    return _redis_client


class CacheNamespace:
    """Cache key namespaces"""

    CONTENT = "cms:content"
    MEDIA = "cms:media"
    USER = "cms:user"
    ROLE = "cms:role"


def make_cache_key(namespace: str, identifier: str) -> str:
    """
    Create cache key with namespace

    Example:
        make_cache_key(CacheNamespace.CONTENT, "article-123")
        # Returns: "cms:content:article-123"
    """
    return f"{namespace}:{identifier}"


async def cache_get(key: str) -> Any | None:
    """
    Get value from cache

    Returns None if key doesn't exist or expired
    """
    redis = get_redis()
    try:
        value = await redis.get(key)
        if value is None:
            return None

        # Deserialize JSON
        return json.loads(value)
    except Exception as e:
        logger.warning(f"Cache get failed for key: {key}", error=str(e))
        return None


async def cache_set(key: str, value: Any, ttl: int = 300) -> bool:
    """
    Set value in cache with TTL

    Args:
        key: Cache key
        value: Value to cache (will be JSON serialized)
        ttl: Time to live in seconds (default: 5 minutes)

    Returns:
        True if successful, False otherwise
    """
    redis = get_redis()
    try:
        # Serialize to JSON
        serialized = json.dumps(value)
        await redis.setex(key, ttl, serialized)
        return True
    except Exception as e:
        logger.warning(f"Cache set failed for key: {key}", error=str(e))
        return False


async def cache_delete(key: str) -> bool:
    """
    Delete key from cache

    Returns:
        True if key was deleted, False otherwise
    """
    redis = get_redis()
    try:
        deleted = await redis.delete(key)
        return deleted > 0
    except Exception as e:
        logger.warning(f"Cache delete failed for key: {key}", error=str(e))
        return False


async def cache_delete_pattern(pattern: str) -> int:
    """
    Delete all keys matching pattern

    Example:
        await cache_delete_pattern("cms:content:article-*")

    Returns:
        Number of keys deleted
    """
    redis = get_redis()
    try:
        keys = await redis.keys(pattern)
        if not keys:
            return 0

        deleted = await redis.delete(*keys)
        logger.info(f"Deleted {deleted} cache keys", pattern=pattern)
        return deleted
    except Exception as e:
        logger.warning(f"Cache delete pattern failed: {pattern}", error=str(e))
        return 0
