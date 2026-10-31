"""Append-only audit trail of investigator and administrator actions (PostgreSQL)."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone

from app.core.database import connect

logger = logging.getLogger("sfic.audit")

SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_log (
  id BIGSERIAL PRIMARY KEY,
  at TIMESTAMPTZ NOT NULL,
  actor TEXT,
  action TEXT NOT NULL,
  detail JSONB NOT NULL DEFAULT '{}'::jsonb,
  ip TEXT
);
CREATE INDEX IF NOT EXISTS audit_log_at_idx ON audit_log (at DESC);
CREATE INDEX IF NOT EXISTS audit_log_actor_idx ON audit_log (actor, at DESC);
"""
_schema_ready = False


def ensure_schema() -> None:
    global _schema_ready
    if _schema_ready:
        return
    with connect() as connection:
        connection.execute(SCHEMA)
    _schema_ready = True


def reset_for_tests() -> None:
    global _schema_ready
    _schema_ready = False


def record(actor: str | None, action: str, detail: dict | None = None, ip: str | None = None) -> None:
    """Never raises: auditing must not turn a successful action into an error. A failure is logged."""
    try:
        ensure_schema()
        with connect() as connection:
            connection.execute(
                "INSERT INTO audit_log (at,actor,action,detail,ip) VALUES (%s,%s,%s,%s,%s)",
                (datetime.now(timezone.utc), actor, action, json.dumps(detail or {}), ip),
            )
    except Exception as error:  # noqa: BLE001 - see docstring
        logger.error("audit write failed for %s: %s", action, type(error).__name__)


def query(limit: int = 100, actor: str | None = None, action: str | None = None) -> list[dict]:
    clauses, args = [], []
    if actor:
        clauses.append("actor = %s")
        args.append(actor)
    if action:
        clauses.append("action LIKE %s")
        args.append(action.replace("%", "") + "%")
    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    with connect() as connection:
        rows = connection.execute(
            f"SELECT id,at,actor,action,detail,ip FROM audit_log {where} ORDER BY at DESC, id DESC LIMIT %s",
            (*args, limit),
        ).fetchall()
    return [dict(zip(("id", "at", "actor", "action", "detail", "ip"), row)) for row in rows]


def purge_older_than(days: int) -> int:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    with connect() as connection:
        return connection.execute("DELETE FROM audit_log WHERE at < %s", (cutoff,)).rowcount
