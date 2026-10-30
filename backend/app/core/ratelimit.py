import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

from app.core.config import settings

_hits: dict[str, deque] = defaultdict(deque)


def reset() -> None:
    _hits.clear()


def rate_limit(request: Request) -> None:
    now = time.monotonic()
    window = settings.rate_limit_window_seconds
    client = request.client.host if request.client else "unknown"
    hits = _hits[client]
    while hits and now - hits[0] > window:
        hits.popleft()
    if len(hits) >= settings.rate_limit_requests:
        raise HTTPException(429, "Rate limit exceeded", headers={"Retry-After": str(window)})
    hits.append(now)
