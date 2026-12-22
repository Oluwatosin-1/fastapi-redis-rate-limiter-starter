import json
import os
import time
from collections import defaultdict, deque
from typing import Any, Optional

try:
    import redis
except ImportError:  # pragma: no cover
    redis = None


class CacheAndRateLimiter:
    """Redis-backed cache-aside store and sliding-window rate limiter with in-memory fallback."""

    def __init__(self, redis_url: Optional[str] = None) -> None:
        self._client = None
        url = redis_url or os.getenv("REDIS_URL")
        if url and redis is not None:
            try:
                client = redis.Redis.from_url(url, decode_responses=True, socket_connect_timeout=1)
                client.ping()
                self._client = client
            except Exception:
                self._client = None

        self._mem_cache: dict[str, tuple[float, str]] = {}
        self._mem_windows: dict[str, deque[float]] = defaultdict(deque)

    @property
    def backend(self) -> str:
        return "redis" if self._client is not None else "memory"

    def get_json(self, key: str) -> Optional[dict[str, Any]]:
        if self._client is not None:
            raw = self._client.get(key)
            return json.loads(raw) if raw else None

        entry = self._mem_cache.get(key)
        if not entry:
            return None
        expires_at, raw = entry
        if time.time() > expires_at:
            self._mem_cache.pop(key, None)
            return None
        return json.loads(raw)

    def set_json(self, key: str, value: dict[str, Any], ttl_seconds: int = 120) -> None:
        raw = json.dumps(value)
        if self._client is not None:
            self._client.setex(key, ttl_seconds, raw)
            return
        self._mem_cache[key] = (time.time() + ttl_seconds, raw)

    def delete(self, key: str) -> None:
        if self._client is not None:
            self._client.delete(key)
            return
        self._mem_cache.pop(key, None)

    def allow_request(self, key: str, max_requests: int, window_seconds: int) -> tuple[bool, int]:
        now = time.time()
        cutoff = now - window_seconds

        if self._client is not None:
            pipe = self._client.pipeline()
            pipe.zremrangebyscore(key, 0, cutoff)
            pipe.zcard(key)
            pipe.zadd(key, {f"{now}": now})
            pipe.expire(key, window_seconds)
            _, count, _, _ = pipe.execute()
            remaining = max(0, max_requests - int(count) - 1)
            return int(count) < max_requests, remaining

        window = self._mem_windows[key]
        while window and window[0] <= cutoff:
            window.popleft()
        if len(window) >= max_requests:
            return False, 0
        window.append(now)
        return True, max_requests - len(window)
