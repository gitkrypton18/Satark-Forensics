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


GRACE_SECONDS = 600     # a file this young may belong to an upload whose job row is not written yet


def remove_if_unreferenced(connection, recorded: str | None, grace: float = GRACE_SECONDS) -> bool:
    """Delete an evidence file once no job refers to it. Call only AFTER the row deletion has committed, so a
    failed transaction can never leave a job pointing at a missing file. Files touched within `grace` seconds
    are kept (a duplicate upload may be about to reference them)."""
    if not recorded:
        return False
    path = Path(recorded)
    if not _inside(Path(settings.upload_dir), path) or not path.is_file():
        return False
    if connection.execute("SELECT 1 FROM analysis_jobs WHERE request->>'path'=%s LIMIT 1", (recorded,)).fetchone():
        return False
    try:
        if time.time() - path.stat().st_mtime < grace:
            return False
        path.unlink()
    except OSError:
        return False
    return True


def sweep_orphans(connection, grace: float = GRACE_SECONDS) -> int:
    """Remove stored uploads that no job references (for example a request that failed after saving its file)."""
    root = Path(settings.upload_dir)
    if not root.is_dir():
        return 0
    removed = 0
    for path in root.iterdir():
        if path.is_file() and path.suffix != ".part" and remove_if_unreferenced(connection, str(path), grace):
            removed += 1
    return removed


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
        # Files go only after the deletion above has committed (leaving the block commits it).
        with connect() as connection:
            for recorded in {recorded for (recorded,) in rows if recorded}:
                if remove_if_unreferenced(connection, recorded, grace=0):
                    summary["files"] += 1
            summary["files"] += sweep_orphans(connection)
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
