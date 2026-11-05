"""Analyst workflow on top of analysis jobs: decisions, cases, and related-evidence lookup (PostgreSQL).

A model result is never a verdict. A *decision* is the analyst's own call on one job; it is append-only
(history is kept, the newest counts) and every change is also written to the audit log by the route.
A *case* groups jobs the analyst believes belong together.
"""
from __future__ import annotations

from uuid import UUID, uuid4

from app.core.database import connect
from app.services import job_store

DECISIONS = ("confirmed_fraud", "suspicious", "not_fraud", "needs_more_information")
CASE_STATUSES = ("open", "closed")
MAX_NOTE = 2000
MAX_TITLE = 200
RELATED_INDICATOR_TYPES = ("url", "email_candidate", "phone_candidate", "upi_candidate", "qr_upi_payment")
MAX_RELATED_KEYS = 25

SCHEMA = """
CREATE TABLE IF NOT EXISTS decisions (
  id UUID PRIMARY KEY,
  job_id UUID NOT NULL REFERENCES analysis_jobs(id) ON DELETE CASCADE,
  actor TEXT NOT NULL,
  decision TEXT NOT NULL CHECK (decision IN ('confirmed_fraud','suspicious','not_fraud','needs_more_information')),
  note TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS decisions_job_idx ON decisions (job_id, created_at DESC);
CREATE TABLE IF NOT EXISTS cases (
  id UUID PRIMARY KEY,
  owner TEXT NOT NULL,
  title TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','closed')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS cases_owner_idx ON cases (owner, updated_at DESC);
CREATE TABLE IF NOT EXISTS case_jobs (
  case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  job_id UUID NOT NULL REFERENCES analysis_jobs(id) ON DELETE CASCADE,
  added_by TEXT NOT NULL,
  added_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (case_id, job_id)
);
CREATE INDEX IF NOT EXISTS case_jobs_job_idx ON case_jobs (job_id);
"""
_schema_ready = False


def ensure_schema() -> None:
    global _schema_ready
    if _schema_ready:
        return
    job_store.ensure_schema()  # the tables above reference analysis_jobs
    with connect() as connection:
        connection.execute(SCHEMA)
    _schema_ready = True


def reset_for_tests() -> None:
    global _schema_ready
    _schema_ready = False


# --- decisions ---------------------------------------------------------------------------------

def add_decision(job_id: UUID, actor: str, decision: str, note: str) -> dict:
    if decision not in DECISIONS:
        raise ValueError("unknown decision")
    ident = uuid4()
    with connect() as connection:
        row = connection.execute(
            "INSERT INTO decisions (id,job_id,actor,decision,note) VALUES (%s,%s,%s,%s,%s) RETURNING created_at",
            (ident, job_id, actor, decision, note[:MAX_NOTE])).fetchone()
    return {"id": str(ident), "job_id": str(job_id), "actor": actor, "decision": decision, "note": note[:MAX_NOTE], "created_at": row[0]}


def decisions_for(job_id: UUID) -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            "SELECT id,actor,decision,note,created_at FROM decisions WHERE job_id=%s ORDER BY created_at DESC", (job_id,)).fetchall()
    return [{"id": str(r[0]), "actor": r[1], "decision": r[2], "note": r[3], "created_at": r[4]} for r in rows]


# --- cases -------------------------------------------------------------------------------------

def create_case(owner: str, title: str) -> dict:
    ident = uuid4()
    with connect() as connection:
        row = connection.execute(
            "INSERT INTO cases (id,owner,title) VALUES (%s,%s,%s) RETURNING created_at,updated_at",
            (ident, owner, title[:MAX_TITLE])).fetchone()
    return {"id": str(ident), "owner": owner, "title": title[:MAX_TITLE], "status": "open", "created_at": row[0], "updated_at": row[1], "job_count": 0}


def get_case(case_id: UUID, scope: str | None = None) -> dict | None:
    """`scope` is the viewer's username, or None for an administrator. A case can group analyses from several people
    (an administrator may link any job), but a non-administrator sees only the linked analyses they own, plus a count of
    the others, so case membership is never a way to read someone else's summary."""
    with connect() as connection:
        row = connection.execute("SELECT id,owner,title,status,created_at,updated_at FROM cases WHERE id=%s", (case_id,)).fetchone()
        if row is None:
            return None
        jobs = connection.execute(
            """SELECT j.id,j.status,j.owner,j.created_at,j.request->>'kind',j.result->'risk_assessment'->>'risk_level',
                      (SELECT d.decision FROM decisions d WHERE d.job_id=j.id ORDER BY d.created_at DESC LIMIT 1)
               FROM case_jobs c JOIN analysis_jobs j ON j.id=c.job_id
               WHERE c.case_id=%s AND (%s::text IS NULL OR j.owner=%s) ORDER BY c.added_at""", (case_id, scope, scope)).fetchall()
        hidden = connection.execute(
            """SELECT count(*) FROM case_jobs c JOIN analysis_jobs j ON j.id=c.job_id
               WHERE c.case_id=%s AND %s::text IS NOT NULL AND j.owner IS DISTINCT FROM %s""", (case_id, scope, scope)).fetchone()[0]
    keys = ("id", "status", "owner", "created_at", "kind", "risk_level", "decision")
    return {"id": str(row[0]), "owner": row[1], "title": row[2], "status": row[3], "created_at": row[4], "updated_at": row[5],
            "jobs": [{**dict(zip(keys, j)), "id": str(j[0])} for j in jobs], "hidden_jobs": hidden}


def list_cases(owner: str | None, limit: int = 100) -> list[dict]:
    where, args = ("WHERE c.owner=%s", (owner, limit)) if owner else ("", (limit,))
    with connect() as connection:
        rows = connection.execute(
            f"""SELECT c.id,c.owner,c.title,c.status,c.created_at,c.updated_at,
                       (SELECT count(*) FROM case_jobs x WHERE x.case_id=c.id)
                FROM cases c {where} ORDER BY c.updated_at DESC LIMIT %s""", args).fetchall()
    keys = ("id", "owner", "title", "status", "created_at", "updated_at", "job_count")
    return [{**dict(zip(keys, r)), "id": str(r[0])} for r in rows]


def update_case(case_id: UUID, title: str | None, status: str | None) -> bool:
    if status is not None and status not in CASE_STATUSES:
        raise ValueError("unknown status")
    with connect() as connection:
        row = connection.execute(
            "UPDATE cases SET title=COALESCE(%s,title), status=COALESCE(%s,status), updated_at=now() WHERE id=%s RETURNING id",
            (title[:MAX_TITLE] if title else None, status, case_id)).fetchone()
    return row is not None


def delete_case(case_id: UUID) -> bool:
    with connect() as connection:
        return connection.execute("DELETE FROM cases WHERE id=%s RETURNING id", (case_id,)).fetchone() is not None


def add_job_to_case(case_id: UUID, job_id: UUID, actor: str) -> None:
    with connect() as connection:
        connection.execute("INSERT INTO case_jobs (case_id,job_id,added_by) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING", (case_id, job_id, actor))
        connection.execute("UPDATE cases SET updated_at=now() WHERE id=%s", (case_id,))


def remove_job_from_case(case_id: UUID, job_id: UUID) -> bool:
    with connect() as connection:
        removed = connection.execute("DELETE FROM case_jobs WHERE case_id=%s AND job_id=%s RETURNING job_id", (case_id, job_id)).fetchone()
        if removed:
            connection.execute("UPDATE cases SET updated_at=now() WHERE id=%s", (case_id,))
    return removed is not None


def cases_for_job(job_id: UUID, scope: str | None = None) -> list[dict]:
    """Cases containing this analysis. `scope` is the viewer's username (None for an administrator): a non-administrator
    sees only cases they own, so another person's case title is not revealed through a shared analysis."""
    with connect() as connection:
        rows = connection.execute(
            "SELECT c.id,c.title,c.status FROM case_jobs j JOIN cases c ON c.id=j.case_id "
            "WHERE j.job_id=%s AND (%s::text IS NULL OR c.owner=%s) ORDER BY c.updated_at DESC", (job_id, scope, scope)).fetchall()
    return [{"id": str(r[0]), "title": r[1], "status": r[2]} for r in rows]


# --- related evidence --------------------------------------------------------------------------

def shared_keys(result: dict | None) -> list[tuple[str, str]]:
    """(type, normalized value) pairs that identify the same sender, link or payment handle in other jobs,
    plus the file hash for uploaded evidence. Exact matches only: this finds reuse, it does not infer identity."""
    result = result or {}
    keys = []
    for item in result.get("observed_indicators", []):
        if item.get("type") in RELATED_INDICATOR_TYPES and item.get("normalized"):
            keys.append((item["type"], item["normalized"]))
    digest = (result.get("media") or {}).get("file_sha256")
    if digest:
        keys.append(("file_sha256", digest))
    return list(dict.fromkeys(keys))[:MAX_RELATED_KEYS]


def related_jobs(job_id: UUID, result: dict | None, owner: str | None, limit: int = 20) -> list[dict]:
    """Other jobs sharing an indicator (or the same file). owner=None searches everyone's (administrators)."""
    keys = shared_keys(result)
    if not keys:
        return []
    clauses, args = [], []
    for kind, value in keys:
        if kind == "file_sha256":
            clauses.append("j.result @> %s::jsonb")
            args.append('{"media":{"file_sha256":%s}}' % _json_string(value))
        else:
            clauses.append("j.result @> %s::jsonb")
            args.append('{"observed_indicators":[{"type":%s,"normalized":%s}]}' % (_json_string(kind), _json_string(value)))
    sql = f"""SELECT j.id,j.status,j.owner,j.created_at,j.request->>'kind',j.result->'risk_assessment'->>'risk_level',
                     (SELECT d.decision FROM decisions d WHERE d.job_id=j.id ORDER BY d.created_at DESC LIMIT 1),
                     j.result AS result
              FROM analysis_jobs j WHERE j.id<>%s AND j.status='succeeded' AND ({' OR '.join(clauses)})
              {"AND j.owner=%s" if owner else ""} ORDER BY j.created_at DESC LIMIT %s"""
    params = [job_id, *args, *([owner] if owner else []), limit]
    with connect() as connection:
        rows = connection.execute(sql, params).fetchall()
    mine = set(keys)
    out = []
    for r in rows:
        theirs = set(shared_keys(r[7]))
        out.append({"id": str(r[0]), "status": r[1], "owner": r[2], "created_at": r[3], "kind": r[4], "risk_level": r[5], "decision": r[6],
                    "shared": [{"type": t, "value": v} for t, v in sorted(mine & theirs)]})
    return out


def _json_string(value: str) -> str:
    import json
    return json.dumps(value)
