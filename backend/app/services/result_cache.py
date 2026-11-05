"""Small in-memory cache for public check answers.

The same scam text is forwarded to many people, so repeat checks are common and cheap to serve from memory. The key
is a SHA-256 of the kind and the exact text; the value is the citizen-facing answer. Nothing is written to disk, entries
expire after a few minutes, and a miss simply runs the analysis, so this only ever saves time. Set
RESULT_CACHE_MAX=0 to turn it off.
"""
from __future__ import annotations

import hashlib
import threading
import time
from collections import OrderedDict

from app.core.config import settings

_lock = threading.Lock()
_entries: OrderedDict[str, tuple[float, dict]] = OrderedDict()
hits = 0
misses = 0


def key(kind: str, text: str) -> str:
    return hashlib.sha256(f"{kind}\x1f{text}".encode("utf-8")).hexdigest()


def sweep() -> int:
    """Drops every expired entry now and returns how many went. Expiry alone only hides an entry; this frees it."""
    now = time.monotonic()
    with _lock:
        dead = [k for k, (until, _) in _entries.items() if until <= now]
        for k in dead:
            del _entries[k]
    return len(dead)


def _sweeper() -> None:
    while True:
        time.sleep(60)
        sweep()


_sweeper_started = False


def _ensure_sweeper() -> None:
    global _sweeper_started
    if _sweeper_started:
        return
    _sweeper_started = True
    threading.Thread(target=_sweeper, name="result-cache-sweeper", daemon=True).start()


def get(k: str) -> dict | None:
    global hits, misses
    if settings.result_cache_max <= 0:
        return None
    with _lock:
        entry = _entries.get(k)
        if entry and entry[0] > time.monotonic():
            _entries.move_to_end(k)
            hits += 1
            return dict(entry[1])
        if entry:
            del _entries[k]
        misses += 1
    return None


def put(k: str, value: dict) -> None:
    if settings.result_cache_max <= 0:
        return
    _ensure_sweeper()
    with _lock:
        _entries[k] =(time.monotonic() + settings.result_cache_ttl_seconds, dict(value))
        _entries.move_to_end(k)
        while len(_entries) > settings.result_cache_max:
            _entries.popitem(last=False)


def stats() -> dict:
    with _lock:
        return {"entries": len(_entries), "hits": hits, "misses": misses}


def clear() -> None:
    global hits, misses
    with _lock:
        _entries.clear()
        hits = misses = 0
