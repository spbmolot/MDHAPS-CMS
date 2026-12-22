"""Cache-aside pattern decorators and utilities"""

import functools
import hashlib
import inspect
from typing import Any, Callable, TypeVar

from app.core.logging import get_logger
from app.core.redis import (
    CacheNamespace,
    cache_delete,
    cache_delete_pattern,
    cache_get,
    cache_set,
    make_cache_key,
)

logger = get_logger(__name__)

T = TypeVar("T")


def cache_key_from_args(namespace: str, *args, **kwargs) -> str:
    """
    Generate cache key from function arguments

    Creates deterministic key by hashing arguments
    """
    # Convert args and kwargs to string
    key_parts = [str(arg) for arg in args]
    key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
    key_string = ":".join(key_parts)

    # Hash for consistent length
    key_hash = hashlib.md5(key_string.encode()).hexdigest()[:12]

    return make_cache_key(namespace, key_hash)


def cached(
    namespace: str,
    ttl: int = 300,
    key_builder: Callable | None = None,
) -> Callable:
    """
    Cache-aside pattern decorator

    Usage:
        @cached(namespace=CacheNamespace.CONTENT, ttl=600)
        async def get_content_by_id(content_id: str) -> Content | None:
            # Will be cached for 10 minutes
            return await repository.get_by_id(content_id)

    Args:
        namespace: Cache namespace (e.g., CacheNamespace.CONTENT)
        ttl: Time to live in seconds
        key_builder: Optional custom key builder function
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            # Build cache key
            if key_builder:
                cache_key = key_builder(*args, **kwargs)
            else:
                cache_key = cache_key_from_args(namespace, *args, **kwargs)

            # Try to get from cache
            cached_value = await cache_get(cache_key)
            if cached_value is not None:
                logger.debug(f"Cache hit", key=cache_key, function=func.__name__)
                return cached_value

            # Cache miss - call function
            logger.debug(f"Cache miss", key=cache_key, function=func.__name__)
            result = await func(*args, **kwargs)

            # Store in cache if result is not None
            if result is not None:
                await cache_set(cache_key, result, ttl)

            return result

        return wrapper

    return decorator


def invalidate_cache(namespace: str, identifier: str | None = None) -> Callable:
    """
    Decorator to invalidate cache after function execution

    Usage:
        @invalidate_cache(namespace=CacheNamespace.CONTENT, identifier="content_id")
        async def update_content(content_id: str, data: dict) -> Content:
            # After this function, cache will be invalidated
            return await repository.update(content_id, **data)

    Args:
        namespace: Cache namespace
        identifier: Argument name that contains the ID (e.g., "content_id")
                   If None, invalidates entire namespace
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            # Execute function
            result = await func(*args, **kwargs)

            # Invalidate cache
            if identifier:
                # Get ID from arguments
                sig = inspect.signature(func)
                bound_args = sig.bind(*args, **kwargs)
                bound_args.apply_defaults()

                if identifier in bound_args.arguments:
                    id_value = bound_args.arguments[identifier]
                    cache_key = make_cache_key(namespace, id_value)
                    await cache_delete(cache_key)
                    logger.debug(f"Invalidated cache", key=cache_key)
            else:
                # Invalidate entire namespace
                pattern = f"{namespace}:*"
                await cache_delete_pattern(pattern)
                logger.debug(f"Invalidated namespace", namespace=namespace)

            return result

        return wrapper

    return decorator


class CacheManager:
    """Cache manager for manual cache operations"""

    def __init__(self, namespace: str):
        self.namespace = namespace

    def make_key(self, identifier: str) -> str:
        """Make cache key for this namespace"""
        return make_cache_key(self.namespace, identifier)

    async def get(self, identifier: str) -> Any | None:
        """Get value from cache"""
        key = self.make_key(identifier)
        return await cache_get(key)

    async def set(self, identifier: str, value: Any, ttl: int = 300) -> bool:
        """Set value in cache"""
        key = self.make_key(identifier)
        return await cache_set(key, value, ttl)

    async def delete(self, identifier: str) -> bool:
        """Delete value from cache"""
        key = self.make_key(identifier)
        return await cache_delete(key)

    async def clear(self) -> int:
        """Clear all cache in this namespace"""
        pattern = f"{self.namespace}:*"
        return await cache_delete_pattern(pattern)


# Pre-configured cache managers
content_cache = CacheManager(CacheNamespace.CONTENT)
media_cache = CacheManager(CacheNamespace.MEDIA)
user_cache = CacheManager(CacheNamespace.USER)
role_cache = CacheManager(CacheNamespace.ROLE)
