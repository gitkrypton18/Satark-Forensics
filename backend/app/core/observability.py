"""Request IDs, timing, JSON access logs, in-process latency metrics and baseline response headers.

Logs carry the method, the path (never the query string or body), the status and the duration, so nothing a person
submitted can end up in a log. Metrics are in memory and reset on restart; they are for operators, not analytics.
"""
from __future__ import annotations

import json
import logging
import re
import threading
import time
import uuid
from collections import Counter, deque

from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

access_log = logging.getLogger("sfic.access")
_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
_ID_SEGMENT = re.compile(r"/(?:\d+|[0-9a-f]{16,})(?=/|$)")
_started = time.time()


class _Metrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._recent: deque[tuple[str, int, float]] = deque(maxlen=3000)
        self._status: Counter[str] = Counter()

    def add(self, group: str, status: int, ms: float) -> None:
        with self._lock:
            self._recent.append((group, status, ms))
            self._status[f"{status // 100}xx"] += 1

    def snapshot(self) -> dict:
        with self._lock:
            recent = list(self._recent)
            status = dict(self._status)
        groups: dict[str, list[float]] = {}
        errors: Counter[str] = Counter()
        for group, code, ms in recent:
            groups.setdefault(group, []).append(ms)
            if code >= 500:
                errors[group] += 1

        def pct(values: list[float], q: float) -> float:
            ordered = sorted(values)
            return round(ordered[min(len(ordered) - 1, int(q * len(ordered)))], 1)

        return {
            "uptime_seconds": int(time.time() - _started),
            "window_requests": len(recent),
            "status_totals": status,
            "routes": {g: {"count": len(v), "p50_ms": pct(v, 0.5), "p95_ms": pct(v, 0.95), "errors_5xx": errors[g]}
                       for g, v in sorted(groups.items())},
        }


metrics = _Metrics()


def route_group(path: str) -> str:
    path = _ID_SEGMENT.sub("/{id}", path)
    parts = [p for p in path.split("/") if p]
    return "/".join(parts[2:4]) if parts[:2] == ["api", "v1"] and len(parts) > 2 else "other"


class ObservabilityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        supplied = request.headers.get("x-request-id", "")
        request_id = supplied if _REQUEST_ID.match(supplied) else uuid.uuid4().hex
        request.state.request_id = request_id
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception as error:  # noqa: BLE001  the type is logged, never the message
            ms = (time.perf_counter() - started) * 1000
            access_log.error(json.dumps({"event": "unhandled", "id": request_id, "path": request.url.path, "error": type(error).__name__, "ms": round(ms, 1)}))
            metrics.add(route_group(request.url.path), 500, ms)
            return JSONResponse({"detail": "Internal error", "request_id": request_id}, status_code=500, headers={"X-Request-ID": request_id})
        ms = (time.perf_counter() - started) * 1000
        group = route_group(request.url.path)
        metrics.add(group, response.status_code, ms)
        response.headers["X-Request-ID"] = request_id
        response.headers["Server-Timing"] = f"app;dur={ms:.1f}"
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        if request.url.path != "/api/v1/health/live":
            access_log.info(json.dumps({"event": "request", "id": request_id, "method": request.method, "path": request.url.path,
                                        "status": response.status_code, "ms": round(ms, 1)}))
        return response
