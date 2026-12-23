"""Lightweight in-memory sliding-window rate limiter.

Suitable for a single-process deployment (and local development). For a
multi-worker / multi-instance production deployment swap the storage for
Redis. Limits are read from settings on every request so tests can adjust
them at runtime.
"""
import threading
import time
from collections import defaultdict, deque
from typing import Callable, Deque, Dict

from fastapi import HTTPException, Request, status

from .config import settings


class SlidingWindowLimiter:
    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        with self._lock:
            bucket = self._hits[key]
            cutoff = now - window_seconds
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                retry_after = max(1, int(window_seconds - (now - bucket[0])) + 1)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait a moment and try again.",
                    headers={"Retry-After": str(retry_after)},
                )
            bucket.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = SlidingWindowLimiter()


def rate_limit(scope: str, settings_attr: str, window_seconds: int = 60) -> Callable:
    """Dependency factory: limits requests per client IP for the given scope."""

    def dependency(request: Request) -> None:
        limit = int(getattr(settings, settings_attr, 0) or 0)
        if limit <= 0:
            return
        client_host = request.client.host if request.client else "unknown"
        limiter.check(f"{scope}:{client_host}", limit, window_seconds)

    return dependency
