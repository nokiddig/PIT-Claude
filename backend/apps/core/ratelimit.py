"""Fixed-window rate limiting on the shared database cache."""

from django.core.cache import cache


def hit(scope, key, limit, window_seconds):
    """Count one attempt; return False when the limit for this window is exceeded."""
    cache_key = f"rl:{scope}:{key}"
    if cache.add(cache_key, 1, window_seconds):
        return True
    try:
        count = cache.incr(cache_key)
    except ValueError:  # expired between add and incr
        cache.add(cache_key, 1, window_seconds)
        return True
    return count <= limit


def reset(scope, key):
    cache.delete(f"rl:{scope}:{key}")
