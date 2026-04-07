"""
cache_service.py
----------------
Redis-based caching for production deployments.
Falls back to in-memory cache if Redis is unavailable.

Features:
- Shared cache across all worker processes
- TTL-based expiration
- JSON serialization for complex objects
- Graceful fallback to in-memory when Redis unavailable
"""

import json
import logging
import os
from datetime import datetime
from functools import wraps
from threading import Lock
from typing import Any, Optional

logger = logging.getLogger("cache")

# Redis client (lazy initialization)
_redis_client = None
_redis_available = None

# Fallback in-memory cache
_memory_cache: dict = {}
_memory_cache_lock = Lock()


def _get_redis():
    """Get Redis client, initializing if needed."""
    global _redis_client, _redis_available
    
    if _redis_available is False:
        return None
    
    if _redis_client is None:
        redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        try:
            import redis
            _redis_client = redis.from_url(
                redis_url,
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
            )
            # Test connection
            _redis_client.ping()
            _redis_available = True
            logger.info(f"Redis connected: {redis_url}")
        except Exception as e:
            logger.warning(f"Redis unavailable ({e}), using in-memory cache")
            _redis_available = False
            return None
    
    return _redis_client


def _serialize(value: Any) -> str:
    """Serialize value to JSON string."""
    def default(obj):
        if hasattr(obj, 'isoformat'):
            return obj.isoformat()
        return str(obj)
    return json.dumps(value, default=default)


def _deserialize(data: str) -> Any:
    """Deserialize JSON string to value."""
    return json.loads(data)


# ══════════════════════════════════════════════════════════════════════════════
# PUBLIC API
# ══════════════════════════════════════════════════════════════════════════════

def get(key: str) -> Optional[Any]:
    """
    Get a value from cache.
    Returns None if not found or expired.
    """
    redis = _get_redis()
    
    if redis:
        try:
            data = redis.get(f"qa:{key}")
            if data:
                return _deserialize(data)
        except Exception as e:
            logger.warning(f"Redis get error: {e}")
    
    # Fallback to memory cache
    with _memory_cache_lock:
        entry = _memory_cache.get(key)
        if entry:
            if entry["expires_at"] > datetime.now().timestamp():
                return entry["data"]
            else:
                del _memory_cache[key]
    
    return None


def set(key: str, value: Any, ttl: int = 30) -> bool:
    """
    Set a value in cache with TTL (seconds).
    Returns True on success.
    """
    redis = _get_redis()
    
    if redis:
        try:
            redis.setex(f"qa:{key}", ttl, _serialize(value))
            return True
        except Exception as e:
            logger.warning(f"Redis set error: {e}")
    
    # Fallback to memory cache
    with _memory_cache_lock:
        _memory_cache[key] = {
            "data": value,
            "expires_at": datetime.now().timestamp() + ttl,
        }
    return True


def delete(key: str) -> bool:
    """Delete a key from cache."""
    redis = _get_redis()
    
    if redis:
        try:
            redis.delete(f"qa:{key}")
        except Exception:
            pass
    
    with _memory_cache_lock:
        _memory_cache.pop(key, None)
    
    return True


def invalidate_pattern(pattern: str) -> int:
    """
    Delete all keys matching a pattern.
    Pattern uses * as wildcard.
    Returns count of deleted keys.
    """
    count = 0
    redis = _get_redis()
    
    if redis:
        try:
            keys = redis.keys(f"qa:{pattern}")
            if keys:
                count = redis.delete(*keys)
        except Exception as e:
            logger.warning(f"Redis invalidate error: {e}")
    
    # Also clear matching memory cache entries
    with _memory_cache_lock:
        import fnmatch
        to_delete = [k for k in _memory_cache.keys() if fnmatch.fnmatch(k, pattern)]
        for k in to_delete:
            del _memory_cache[k]
            count += 1
    
    return count


def clear_all() -> int:
    """Clear all QA cache entries."""
    count = 0
    redis = _get_redis()
    
    if redis:
        try:
            keys = redis.keys("qa:*")
            if keys:
                count = redis.delete(*keys)
        except Exception:
            pass
    
    with _memory_cache_lock:
        count += len(_memory_cache)
        _memory_cache.clear()
    
    return count


# ══════════════════════════════════════════════════════════════════════════════
# DECORATOR FOR EASY CACHING
# ══════════════════════════════════════════════════════════════════════════════

def cached(ttl: int = 30, key_prefix: str = ""):
    """
    Decorator to cache function results.
    
    Usage:
        @cached(ttl=60, key_prefix="dashboard")
        def get_dashboard_data(board: str = None):
            ...
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Build cache key from function name and arguments
            key_parts = [key_prefix or func.__name__]
            key_parts.extend(str(a) for a in args)
            key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
            cache_key = ":".join(key_parts)
            
            # Try to get from cache
            cached_result = get(cache_key)
            if cached_result is not None:
                return cached_result
            
            # Call function and cache result
            result = func(*args, **kwargs)
            set(cache_key, result, ttl)
            return result
        
        # Add method to invalidate this function's cache
        def invalidate(*args, **kwargs):
            key_parts = [key_prefix or func.__name__]
            key_parts.extend(str(a) for a in args)
            key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
            cache_key = ":".join(key_parts)
            delete(cache_key)
        
        wrapper.invalidate = invalidate
        wrapper.invalidate_all = lambda: invalidate_pattern(f"{key_prefix or func.__name__}:*")
        
        return wrapper
    return decorator


def get_stats() -> dict:
    """Get cache statistics."""
    redis = _get_redis()
    
    stats = {
        "backend": "redis" if redis else "memory",
        "memory_entries": len(_memory_cache),
    }
    
    if redis:
        try:
            info = redis.info("memory")
            stats["redis_used_memory"] = info.get("used_memory_human", "unknown")
            stats["redis_keys"] = redis.dbsize()
        except Exception:
            pass
    
    return stats
