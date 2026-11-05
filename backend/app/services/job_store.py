"""Durable PostgreSQL storage for analysis jobs and their results."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import UUID, uuid4

import psycopg

from app.core.config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS analysis_jobs (
  id UUID PRIMARY KEY,
  status TEXT NOT NULL CHECK (status IN ('queued','running','succeeded','failed')),
  request JSONB NOT NULL,
  result JSONB,
  error TEXT,
  attempts INTEGER NOT NULL DEFAULT 0,
  idempotency_key TEXT,
  owner TEXT,
  created_at TIMESTAMPTZ NOT NULL,
  updated_at TIMESTAMPTZ NOT NULL,
  started_at TIMESTAMPTZ,
  finished_at TIMESTAMPTZ
);
ALTER TABLE analysis_jobs ADD COLUMN IF NOT EXISTS idempotency_key TEXT;
ALTER TABLE analysis_jobs ADD COLUMN IF NOT EXISTS owner TEXT;
CREATE INDEX IF NOT EXISTS analysis_jobs_created_at_idx ON analysis_jobs (created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS analysis_jobs_idempotency_idx
  ON analysis_jobs (idempotency_key) WHERE idempotency_key IS NOT NULL;
"""

_COLUMNS = ("id", "status", "request", "result", "error", "attempts",
            "created_at", "updated_at", "started_at", "finished_at", "owner")
_schema_ready = False


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _connect():
    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is not configured")
    return psycopg.connect(settings.database_url, connect_timeout=3)


def ensure_schema() -> None:
    """Idempotent; the DDL runs once per process."""
    global _schema_ready
    if _schema_ready:
        return
    with _connect() as connection:
        connection.execute(SCHEMA)
    _schema_ready = True


def reset_for_tests() -> None:
    global _schema_ready
    _schema_ready = False


def create(request: dict, idempotency_key: str | None = None, owner: str | None = None) -> tuple[UUID, bool]:
    """Insert a queued job. A repeated idempotency key returns the original job.
    Keys are scoped to the owner so one user's key can never reach another's job."""
    if idempotency_key and owner:
        idempotency_key = f"{owner}:{idempotency_key}"
    job_id, now = uuid4(), _now()
    with _connect() as connection:
        row = connection.execute(
            """INSERT INTO analysis_jobs (id,status,request,idempotency_key,owner,created_at,updated_at)
               VALUES (%s,'queued',%s,%s,%s,%s,%s)
               ON CONFLICT (idempotency_key) WHERE idempotency_key IS NOT NULL DO NOTHING
               RETURNING id""",
            (job_id, json.dumps(request), idempotency_key, owner, now, now),
        ).fetchone()
        if row is not None:
            return row[0], True
        existing = connection.execute(
            "SELECT id FROM analysis_jobs WHERE idempotency_key=%s", (idempotency_key,)
        ).fetchone()
    return existing[0], False


def claim(job_id: UUID) -> bool:
    now = _now()
    with _connect() as connection:
        row = connection.execute(
            """UPDATE analysis_jobs SET status='running', attempts=attempts+1,
               started_at=%s, updated_at=%s
               WHERE id=%s AND status='queued' AND attempts < %s RETURNING id""",
            (now, now, job_id, settings.job_max_attempts),
        ).fetchone()
    return row is not None


def succeed(job_id: UUID, result: dict) -> None:
    now = _now()
    with _connect() as connection:
        connection.execute(
            "UPDATE analysis_jobs SET status='succeeded',result=%s,error=NULL,updated_at=%s,finished_at=%s WHERE id=%s",
            (json.dumps(result), now, now, job_id),
        )


def fail(job_id: UUID, error: str) -> None:
    now = _now()
    with _connect() as connection:
        connection.execute(
            "UPDATE analysis_jobs SET status='failed',error=%s,updated_at=%s,finished_at=%s WHERE id=%s",
            (error[:200], now, now, job_id),
        )


def retry_or_fail(job_id: UUID, error: str) -> str:
    """Return the job to the queue while attempts remain, otherwise fail it. Returns the new status."""
    now = _now()
    with _connect() as connection:
        row = connection.execute(
            """UPDATE analysis_jobs
               SET status = CASE WHEN attempts < %s THEN 'queued' ELSE 'failed' END,
                   error=%s, updated_at=%s,
                   finished_at = CASE WHEN attempts < %s THEN NULL ELSE %s END
               WHERE id=%s AND status='running' RETURNING status""",
            (settings.job_max_attempts, error[:200], now, settings.job_max_attempts, now, job_id),
        ).fetchone()
    return row[0] if row else "failed"


def recover() -> list[dict]:
    """Startup recovery for a single API process: jobs left 'running' by a crash are
    requeued (or failed once attempts are exhausted); returns the jobs to dispatch."""
    now = _now()
    with _connect() as connection:
        connection.execute(
            """UPDATE analysis_jobs SET status='queued', error='interrupted; requeued', updated_at=%s
               WHERE status='running' AND attempts < %s""",
            (now, settings.job_max_attempts),
        )
        connection.execute(
            """UPDATE analysis_jobs SET status='failed', error='interrupted; attempts exhausted',
               updated_at=%s, finished_at=%s
               WHERE status IN ('running','queued') AND attempts >= %s""",
            (now, now, settings.job_max_attempts),
        )
        rows = connection.execute(
            "SELECT id,request FROM analysis_jobs WHERE status='queued' ORDER BY created_at"
        ).fetchall()
    return [{"id": row[0], "request": row[1]} for row in rows]


def queued(limit: int, exclude: list[UUID]) -> list[dict]:
    """Oldest jobs still waiting in the database, skipping ones already handed to the workers."""
    with _connect() as connection:
        rows = connection.execute(
            "SELECT id,request FROM analysis_jobs WHERE status='queued' AND NOT (id = ANY(%s::uuid[])) ORDER BY created_at LIMIT %s",
            (list(exclude), limit)).fetchall()
    return [{"id": row[0], "request": row[1]} for row in rows]


def get(job_id: UUID) -> dict | None:
    with _connect() as connection:
        row = connection.execute(
            f"SELECT {','.join(_COLUMNS)} FROM analysis_jobs WHERE id=%s", (job_id,)
        ).fetchone()
    return dict(zip(_COLUMNS, row)) if row else None


def list_jobs(owner: str | None, limit: int = 50) -> list[dict]:
    """Recent jobs as light summaries (no request or full result). owner=None lists all."""
    from app.services import case_store   # the summary shows the latest analyst decision; creating its table is idempotent
    case_store.ensure_schema()
    where, args = ("WHERE owner=%s", (owner, limit)) if owner else ("", (limit,))
    with _connect() as connection:
        rows = connection.execute(
            f"""SELECT id,status,owner,created_at,finished_at,request->>'kind',
                       result->'risk_assessment'->>'risk_level',
                       result->'components'->'intent'->'predictions'->0->>'label',
                       coalesce(request->>'source_app', request->>'source','analyst'),
                       coalesce(jsonb_array_length(result->'observed_indicators'),0),
                       (SELECT d.decision FROM decisions d WHERE d.job_id=analysis_jobs.id ORDER BY d.created_at DESC LIMIT 1)
                FROM analysis_jobs {where} ORDER BY created_at DESC LIMIT %s""", args).fetchall()
    keys = ("id", "status", "owner", "created_at", "finished_at", "kind", "risk_level", "scam_type", "source", "indicator_count", "decision")
    return [dict(zip(keys, row)) for row in rows]


def queue_depth() -> dict:
    """Jobs waiting or running, for the operator metrics endpoint."""
    with _connect() as connection:
        rows = connection.execute("SELECT status, count(*) FROM analysis_jobs WHERE status IN ('queued','running') GROUP BY status").fetchall()
    return {status: count for status, count in rows}
