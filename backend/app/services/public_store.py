"""Anonymous usage counts for the public Check page, plus citizen incident reports for the district office.

Usage counts store only a category: when, what kind of content, the risk level, the predicted scam type and what
the visitor did next. Never the text, links, files, addresses or any identifier.

A *report* is different and only exists when a visitor chooses to send one: the summary they approved, optional
contact details and a consent flag. It is stored for administrators and says so to the visitor. It is not a
police complaint; the visitor is told to report to 1930 / cybercrime.gov.in as well.
"""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone

from app.core.database import connect

EVENTS = ("check", "report_opened", "report_copied", "report_sent", "feedback_false_alarm", "feedback_missed")
KINDS = ("message", "url", "email", "transcript", "image", "pdf", "email_file", "audio")
LEVELS = ("high", "medium", "low", "insufficient_evidence")

SCHEMA = """
CREATE TABLE IF NOT EXISTS public_events (
  id BIGSERIAL PRIMARY KEY,
  at TIMESTAMPTZ NOT NULL DEFAULT now(),
  event TEXT NOT NULL,
  kind TEXT,
  risk_level TEXT,
  scam_type TEXT
);
CREATE INDEX IF NOT EXISTS public_events_at_idx ON public_events (at DESC);
CREATE TABLE IF NOT EXISTS citizen_reports (
  id BIGSERIAL PRIMARY KEY,
  reference TEXT NOT NULL UNIQUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  kind TEXT,
  risk_level TEXT,
  scam_type TEXT,
  incident_when TEXT NOT NULL DEFAULT '',
  channel TEXT NOT NULL DEFAULT '',
  amount_lost TEXT NOT NULL DEFAULT '',
  details TEXT NOT NULL DEFAULT '',
  indicators JSONB NOT NULL DEFAULT '[]'::jsonb,
  contact TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new','reviewing','forwarded','closed')),
  admin_note TEXT NOT NULL DEFAULT '',
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE citizen_reports ADD COLUMN IF NOT EXISTS reporter_type TEXT NOT NULL DEFAULT '';
CREATE INDEX IF NOT EXISTS citizen_reports_created_idx ON citizen_reports (created_at DESC);
CREATE TABLE IF NOT EXISTS advisories (
  id BIGSERIAL PRIMARY KEY,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  created_by TEXT NOT NULL DEFAULT '',
  severity TEXT NOT NULL DEFAULT 'info' CHECK (severity IN ('info','warning','urgent')),
  title TEXT NOT NULL,
  body TEXT NOT NULL,
  translations JSONB NOT NULL DEFAULT '{}'::jsonb,
  active BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE INDEX IF NOT EXISTS advisories_created_idx ON advisories (created_at DESC);
"""
REPORT_STATUSES = ("new", "reviewing", "forwarded", "closed")
REPORTER_TYPES = ("", "citizen", "student", "government_employee", "organisation", "other")
LIMITS = {"incident_when": 100, "channel": 100, "amount_lost": 40, "details": 4000, "contact": 200, "admin_note": 2000}
MAX_INDICATORS = 20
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


def record(event: str, kind: str | None = None, risk_level: str | None = None, scam_type: str | None = None) -> None:
    """Never raises: counting must not break a visitor's check. Unknown values are dropped, not stored."""
    if event not in EVENTS:
        return
    try:
        ensure_schema()
        with connect() as connection:
            connection.execute(
                "INSERT INTO public_events (event,kind,risk_level,scam_type) VALUES (%s,%s,%s,%s)",
                (event, kind if kind in KINDS else None, risk_level if risk_level in LEVELS else None,
                 (scam_type or "")[:60] or None))
    except Exception:  # noqa: BLE001
        pass


def summary(days: int = 30) -> dict:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    with connect() as connection:
        def rows(sql):
            return connection.execute(sql, (since,)).fetchall()
        events = dict(rows("SELECT event,count(*) FROM public_events WHERE at>=%s GROUP BY event"))
        by_level = dict(rows("SELECT risk_level,count(*) FROM public_events WHERE at>=%s AND event='check' AND risk_level IS NOT NULL GROUP BY risk_level"))
        by_kind = dict(rows("SELECT kind,count(*) FROM public_events WHERE at>=%s AND event='check' AND kind IS NOT NULL GROUP BY kind"))
        by_type = rows("SELECT scam_type,count(*) FROM public_events WHERE at>=%s AND event='check' AND scam_type IS NOT NULL GROUP BY scam_type ORDER BY 2 DESC LIMIT 10")
        daily = rows("SELECT date_trunc('day',at)::date,count(*) FROM public_events WHERE at>=%s AND event='check' GROUP BY 1 ORDER BY 1")
    return {"days": days, "checks": events.get("check", 0), "reports_by_status": report_counts(), "reports_opened": events.get("report_opened", 0),
            "reports_copied": events.get("report_copied", 0), "by_level": by_level, "by_kind": by_kind,
            "top_scam_types": [{"type": t, "count": c} for t, c in by_type],
            "daily_checks": [{"day": str(d), "count": c} for d, c in daily],
            "note": "Counts only. No message text, link, file or personal detail is stored for these figures."}


# --- citizen reports ----------------------------------------------------------------------------

def create_report(data: dict) -> str:
    """Store one report the visitor chose to send. Returns the reference they can quote. Raises on failure:
    unlike a usage count, the visitor must know whether their report was received."""
    import json
    ensure_schema()
    clip = lambda key: str(data.get(key) or "")[:LIMITS[key]]  # noqa: E731
    indicators = [str(v)[:300] for v in (data.get("indicators") or [])][:MAX_INDICATORS]
    kind, level = data.get("kind"), data.get("risk_level")
    from psycopg.errors import UniqueViolation
    for attempt in range(4):
        reference = "SK-" + secrets.token_hex(6).upper()   # 48 bits: guessing or colliding is impractical; older 32-bit receipts still track
        try:
            with connect() as connection:
                connection.execute(
                    """INSERT INTO citizen_reports (reference,kind,risk_level,scam_type,incident_when,channel,amount_lost,details,indicators,contact,reporter_type)
                       VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (reference, kind if kind in KINDS else None, level if level in LEVELS else None,
                     (data.get("scam_type") or "")[:60] or None, clip("incident_when"), clip("channel"), clip("amount_lost"),
                     clip("details"), json.dumps(indicators), clip("contact"),
                     data.get("reporter_type") if data.get("reporter_type") in REPORTER_TYPES else ""))
            return reference
        except UniqueViolation:
            if attempt == 3:
                raise
    raise RuntimeError("unreachable")


_REPORT_COLUMNS = ("id", "reference", "created_at", "kind", "risk_level", "scam_type", "incident_when", "channel",
                   "amount_lost", "details", "indicators", "contact", "status", "admin_note", "updated_at", "reporter_type")


def list_reports(status: str | None = None, limit: int = 200) -> list[dict]:
    where, args = ("WHERE status=%s", (status, limit)) if status in REPORT_STATUSES else ("", (limit,))
    with connect() as connection:
        rows = connection.execute(
            f"SELECT {','.join(_REPORT_COLUMNS)} FROM citizen_reports {where} ORDER BY created_at DESC LIMIT %s", args).fetchall()
    return [dict(zip(_REPORT_COLUMNS, row)) for row in rows]


def update_report(report_id: int, status: str | None, admin_note: str | None) -> bool:
    if status is not None and status not in REPORT_STATUSES:
        raise ValueError("unknown status")
    with connect() as connection:
        row = connection.execute(
            "UPDATE citizen_reports SET status=COALESCE(%s,status), admin_note=COALESCE(%s,admin_note), updated_at=now() WHERE id=%s RETURNING id",
            (status, admin_note[:LIMITS["admin_note"]] if admin_note is not None else None, report_id)).fetchone()
    return row is not None


def report_counts() -> dict:
    with connect() as connection:
        return dict(connection.execute("SELECT status,count(*) FROM citizen_reports GROUP BY status").fetchall())


# --- report tracking ----------------------------------------------------------------------------

def track_report(reference: str) -> dict | None:
    """What a citizen may see about their own report: its status and dates. Never the officer's note, the contact
    or the details. Unknown and malformed references both return None so callers cannot tell them apart."""
    ref = (reference or "").strip().upper()
    if not (4 <= len(ref) <= 20) or not ref.startswith("SK-"):
        return None
    ensure_schema()
    with connect() as connection:
        row = connection.execute("SELECT status,created_at,updated_at FROM citizen_reports WHERE reference=%s", (ref,)).fetchone()
    if row is None:
        return None
    return {"reference": ref, "status": row[0], "received_at": row[1].isoformat(), "updated_at": row[2].isoformat()}


# --- office advisories (warnings the office shows on the public pages) ---------------------------

ADVISORY_SEVERITIES = ("info", "warning", "urgent")
ADVISORY_LANGS = ("hi", "gu")
ADVISORY_LIMITS = {"title": 120, "body": 1200}


def _clean_translations(raw: dict | None) -> dict:
    out: dict = {}
    for lang in ADVISORY_LANGS:
        item = (raw or {}).get(lang) or {}
        title, body = str(item.get("title") or "").strip(), str(item.get("body") or "").strip()
        if title and body:
            out[lang] = {"title": title[:ADVISORY_LIMITS["title"]], "body": body[:ADVISORY_LIMITS["body"]]}
    return out


def create_advisory(author: str, severity: str, title: str, body: str, translations: dict | None = None) -> int:
    import json
    title, body = title.strip()[:ADVISORY_LIMITS["title"]], body.strip()[:ADVISORY_LIMITS["body"]]
    if severity not in ADVISORY_SEVERITIES or not title or not body:
        raise ValueError("severity, title and body are required")
    ensure_schema()
    with connect() as connection:
        row = connection.execute(
            "INSERT INTO advisories (created_by,severity,title,body,translations) VALUES (%s,%s,%s,%s,%s) RETURNING id",
            (author[:64], severity, title, body, json.dumps(_clean_translations(translations)))).fetchone()
    return row[0]


def list_advisories(active_only: bool = True, limit: int = 20) -> list[dict]:
    ensure_schema()
    where = "WHERE active" if active_only else ""
    with connect() as connection:
        rows = connection.execute(
            f"SELECT id,created_at,created_by,severity,title,body,translations,active FROM advisories {where} ORDER BY created_at DESC LIMIT %s",
            (limit,)).fetchall()
    keys = ("id", "created_at", "created_by", "severity", "title", "body", "translations", "active")
    out = []
    for row in rows:
        item = dict(zip(keys, row))
        item["created_at"] = item["created_at"].isoformat()
        out.append(item)
    return out


def set_advisory_active(advisory_id: int, active: bool) -> bool:
    ensure_schema()
    with connect() as connection:
        row = connection.execute("UPDATE advisories SET active=%s WHERE id=%s RETURNING id", (active, advisory_id)).fetchone()
    return row is not None


def delete_advisory(advisory_id: int) -> bool:
    ensure_schema()
    with connect() as connection:
        row = connection.execute("DELETE FROM advisories WHERE id=%s RETURNING id", (advisory_id,)).fetchone()
    return row is not None


# --- trends for the office ----------------------------------------------------------------------

def report_trends(weeks: int = 12) -> dict:
    """Counts only, from the reports the public chose to send. No details, contacts or indicators."""
    ensure_schema()
    since = datetime.now(timezone.utc) - timedelta(weeks=weeks)
    with connect() as connection:
        def rows(sql):
            return connection.execute(sql, (since,)).fetchall()
        by_type = rows("SELECT COALESCE(scam_type,'Unclassified'),count(*) FROM citizen_reports WHERE created_at>=%s GROUP BY 1 ORDER BY 2 DESC LIMIT 10")
        by_channel = rows("SELECT COALESCE(NULLIF(channel,''),'Not stated'),count(*) FROM citizen_reports WHERE created_at>=%s GROUP BY 1 ORDER BY 2 DESC LIMIT 10")
        by_status = rows("SELECT status,count(*) FROM citizen_reports WHERE created_at>=%s GROUP BY 1")
        by_reporter = rows("SELECT COALESCE(NULLIF(reporter_type,''),'not_stated'),count(*) FROM citizen_reports WHERE created_at>=%s GROUP BY 1 ORDER BY 2 DESC")
        weekly = rows("SELECT date_trunc('week',created_at)::date,count(*) FROM citizen_reports WHERE created_at>=%s GROUP BY 1 ORDER BY 1")
        total = rows("SELECT count(*) FROM citizen_reports WHERE created_at>=%s")[0][0]
        response = rows("SELECT avg(extract(epoch FROM (updated_at-created_at))/3600), count(*) FROM citizen_reports WHERE created_at>=%s AND status<>'new'")[0]
        with_loss = rows("SELECT count(*) FROM citizen_reports WHERE created_at>=%s AND amount_lost ~ '[1-9]'")[0][0]
    return {"weeks": weeks, "total": total, "reports_with_a_loss_stated": with_loss,
            "by_scam_type": [{"label": a, "count": b} for a, b in by_type],
            "by_channel": [{"label": a, "count": b} for a, b in by_channel],
            "by_status": dict(by_status),
            "by_reporter_type": [{"label": a, "count": b} for a, b in by_reporter],
            "weekly": [{"week": str(a), "count": b} for a, b in weekly],
            "average_hours_to_first_update": round(float(response[0]), 1) if response[0] is not None else None,
            "updated_reports": response[1],
            "note": "Counts from reports citizens chose to send. Self-reported and not verified."}


def purge_reports_older_than(days: int, now: datetime | None = None) -> int:
    """Delete citizen reports (and their contact details) older than the agreed retention period."""
    ensure_schema()
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=days)
    with connect() as connection:
        return len(connection.execute("DELETE FROM citizen_reports WHERE created_at < %s RETURNING id", (cutoff,)).fetchall())
