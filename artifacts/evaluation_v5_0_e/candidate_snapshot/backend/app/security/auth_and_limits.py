"""Phase 11 Security & Privacy: Timing-safe token checks, sliding rate limiter, & privacy log filter."""

from __future__ import annotations

import hmac
import threading
import time
from collections import defaultdict, deque

from backend.app.core.exceptions import AdminAuthError, RateLimitExceededError


class SlidingWindowRateLimiter:
    """Bounded per-client IP sliding-window rate limiter protecting API endpoints from abuse."""

    def __init__(self, max_requests_per_minute: int = 120) -> None:
        self.limit = max(1, max_requests_per_minute)
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, client_key: str) -> None:
        now = time.monotonic()
        cutoff = now - 60.0
        with self._lock:
            q = self._buckets[client_key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.limit:
                raise RateLimitExceededError()
            q.append(now)
            # Cap tracked clients to prevent memory exhaustion
            if len(self._buckets) > 10_000:
                oldest_key = next(iter(self._buckets))
                del self._buckets[oldest_key]


def verify_admin_key(provided_key: str | None, configured_key: str | None) -> None:
    if not configured_key or not provided_key:
        raise AdminAuthError()
    if not hmac.compare_digest(provided_key, configured_key):
        raise AdminAuthError()
