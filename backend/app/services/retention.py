"""Optional retention policy for stored evidence and history.

Disabled by default (0 days keeps everything). When UPLOAD_RETENTION_DAYS is set, finished jobs older
than that are deleted together with their stored evidence file, unless another job still uses the same
file (files are named by SHA-256, so identical uploads share one file). AUDIT_RETENTION_DAYS and REPORT_RETENTION_DAYS (citizen reports, including contact details) are separate.
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.core.config import settings
from app.core.database import connect
from app.services import audit_store

logger = logging.getLogger("sfic.retention")
INTERVAL_SECONDS = 6 * 3600


def _inside(root: Path, path: Path) -> bool:
    try:
        return path.resolve().is_relative_to(root.resolve())
    except OSError:
        return False


def purge_expired(now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    summary = {"jobs": 0, "files": 0, "audit": 0, "reports": 0}
    root = Path(settings.upload_dir)
    if settings.upload_retention_days > 0:
        cutoff = now - timedelta(days=settings.upload_retention_days)
        with connect() as connection:
            rows = connection.execute(
                "DELETE FROM analysis_jobs WHERE finished_at IS NOT NULL AND finished_at < %s RETURNING request->>'path'",
                (cutoff,),
            ).fetchall()
            summary["jobs"] = len(rows)
            for (recorded,) in rows:
                if not recorded:
                    continue
                path = Path(recorded)
                if not _inside(root, path):
                    continue  # never delete outside the evidence directory
                still_used = connection.execute(
                    "SELECT 1 FROM analysis_jobs WHERE request->>'path' = %s LIMIT 1", (recorded,)).fetchone()
                if not still_used and path.is_file():
                    path.unlink()
                    summary["files"] += 1
        # abandoned partial writes from a crash
        if root.is_dir():
            stale = time.time() - 86400
            for part in root.glob("*.part"):
                if part.stat().st_mtime < stale:
                    part.unlink(missing_ok=True)
    if settings.audit_retention_days > 0:
        summary["audit"] = audit_store.purge_older_than(settings.audit_retention_days)
    if settings.report_retention_days > 0:
        from app.services import public_store
        summary["reports"] = public_store.purge_reports_older_than(settings.report_retention_days, now)
    if any(summary.values()):
        audit_store.record("system", "retention.purge", summary)
        logger.info("retention purge: %s", summary)
    return summary


def start_background() -> None:
    """Run once now, then every few hours, in a daemon thread. No-op when both policies are off."""
    if settings.upload_retention_days <= 0 and settings.audit_retention_days <= 0 and settings.report_retention_days <= 0:
        return

    def loop() -> None:
        while True:
            try:
                purge_expired()
            except Exception:  # noqa: BLE001
                logger.exception("retention purge failed")
            time.sleep(INTERVAL_SECONDS)

    threading.Thread(target=loop, name="sfic-retention", daemon=True).start()
