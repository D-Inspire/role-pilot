"""Small sliding-window rate limiter.

In-process by default (adequate for the single-user deployment). With REDIS_URL reachable in
production, run a single API replica or swap ``_hits`` for a Redis sorted set.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from app.core.errors import RateLimited

_hits: dict[str, deque[float]] = defaultdict(deque)
_lock = threading.Lock()


def check(key: str, limit: int, window_seconds: float) -> None:
    now = time.monotonic()
    with _lock:
        q = _hits[key]
        while q and now - q[0] > window_seconds:
            q.popleft()
        if len(q) >= limit:
            raise RateLimited("Too many requests — please slow down", details={"retry_after_seconds": int(window_seconds)})
        q.append(now)


def reset() -> None:
    with _lock:
        _hits.clear()
