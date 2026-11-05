"""Aggregates for the staff overview and intelligence reports: counts, trends, patterns, proposed campaigns.

Every number is computed from stored analyses, analyst decisions and consented citizen reports when asked for;
nothing is estimated or extrapolated. Charts built on this are descriptive: a pattern here is a prompt for an
analyst to look, never a finding about who is behind it.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone

from app.core.database import connect
from app.services import graph_service

PERIOD_DAYS = 30
LEVELS = ("high", "medium", "low", "insufficient_evidence")
LOCAL_TZ = "Asia/Kolkata"       # hour-of-day patterns are read in the time zone the citizens live in


def _job_filter(owner: str | None) -> tuple[str, tuple]:
    return ("AND j.owner=%s", (owner,)) if owner else ("", ())


def _trend(c, owner: str | None, days: int) -> list[dict]:
    where, args = _job_filter(owner)
    rows = c.execute(
        f"""SELECT (j.created_at AT TIME ZONE '{LOCAL_TZ}')::date AS day, coalesce(j.result->'risk_assessment'->>'risk_level','insufficient_evidence'), count(*)
            FROM analysis_jobs j WHERE j.status='succeeded' AND j.created_at >= now() - make_interval(days => %s) {where}
            GROUP BY 1, 2""", (days, *args)).fetchall()
    by_day: dict = {}
    for day, level, count in rows:
        by_day.setdefault(day, Counter())[level if level in LEVELS else "insufficient_evidence"] += count
    today = c.execute(f"SELECT (now() AT TIME ZONE '{LOCAL_TZ}')::date").fetchone()[0]
    out = []
    for offset in range(days - 1, -1, -1):
        day = today - timedelta(days=offset)
        counts = by_day.get(day, Counter())
        out.append({"day": day.isoformat(), **{level: counts.get(level, 0) for level in LEVELS}})
    return out


def _heatmap(c, owner: str | None, days: int) -> dict:
    """Weekday (Monday first) by hour of day, counting analyses rated medium or high."""
    where, args = _job_filter(owner)
    rows = c.execute(
        f"""SELECT extract(isodow FROM j.created_at AT TIME ZONE '{LOCAL_TZ}')::int, extract(hour FROM j.created_at AT TIME ZONE '{LOCAL_TZ}')::int, count(*)
            FROM analysis_jobs j WHERE j.status='succeeded' AND j.created_at >= now() - make_interval(days => %s)
              AND j.result->'risk_assessment'->>'risk_level' IN ('high','medium') {where} GROUP BY 1, 2""", (days, *args)).fetchall()
    cells = [[0] * 24 for _ in range(7)]
    for dow, hour, count in rows:
        cells[dow - 1][hour] = count
    return {"cells": cells, "max": max((max(row) for row in cells), default=0), "timezone": LOCAL_TZ}


def _scam_types(c, owner: str | None, days: int) -> list[dict]:
    where, args = _job_filter(owner)
    rows = c.execute(
        f"""SELECT coalesce(j.result->'components'->'intent'->'predictions'->0->>'label','Not classified') AS label,
                   count(*), count(*) FILTER (WHERE j.result->'risk_assessment'->>'risk_level'='high')
            FROM analysis_jobs j WHERE j.status='succeeded' AND j.created_at >= now() - make_interval(days => %s) {where}
            GROUP BY 1 ORDER BY 2 DESC LIMIT 8""", (days, *args)).fetchall()
    return [{"label": label, "count": count, "high": high} for label, count, high in rows]


def _sources(c, owner: str | None, days: int) -> list[dict]:
    where, args = _job_filter(owner)
    rows = c.execute(
        f"""SELECT coalesce(j.request->>'source','analyst'), count(*)
            FROM analysis_jobs j WHERE j.status='succeeded' AND j.created_at >= now() - make_interval(days => %s) {where}
            GROUP BY 1 ORDER BY 2 DESC""", (days, *args)).fetchall()
    return [{"source": source, "count": count} for source, count in rows]


def _decisions(c, owner: str | None) -> dict:
    where, args = ("WHERE j.owner=%s", (owner,)) if owner else ("", ())
    rows = c.execute(
        f"""SELECT d.decision, count(*) FROM (
              SELECT DISTINCT ON (job_id) job_id, decision FROM decisions ORDER BY job_id, created_at DESC) d
            JOIN analysis_jobs j ON j.id=d.job_id {where} GROUP BY 1""", args).fetchall()
    return {decision: count for decision, count in rows}


def _reports(c) -> dict:
    status = dict(c.execute("SELECT status, count(*) FROM citizen_reports GROUP BY 1").fetchall())
    channel = c.execute("SELECT channel, count(*) FROM citizen_reports WHERE channel <> '' GROUP BY 1 ORDER BY 2 DESC LIMIT 6").fetchall()
    with_loss = c.execute("SELECT count(*) FROM citizen_reports WHERE amount_lost ~ '[1-9]'").fetchone()[0]
    return {"by_status": status, "by_channel": [{"channel": ch, "count": n} for ch, n in channel], "reporting_a_loss": with_loss,
            "total": sum(status.values())}


def _campaign_cards(c, g, limit: int = 6) -> list[dict]:
    cards = []
    for campaign in graph_service.campaigns(g, top=limit):
        job_ids = [n[4:] for n in campaign["items"] if n.startswith("job:")]
        refs = [n[7:] for n in campaign["items"] if n.startswith("report:")]
        stamps = []
        if job_ids:
            stamps += [r[0] for r in c.execute("SELECT created_at FROM analysis_jobs WHERE id = ANY(%s::uuid[])", (job_ids,)).fetchall()]
        if refs:
            stamps += [r[0] for r in c.execute("SELECT created_at FROM citizen_reports WHERE reference = ANY(%s)", (refs,)).fetchall()]
        types = Counter(campaign["scam_types"])
        cards.append({
            "id": campaign["id"], "status": campaign["status"], "analyses": len(job_ids), "reports": len(refs),
            "first_seen": min(stamps).isoformat() if stamps else None, "last_seen": max(stamps).isoformat() if stamps else None,
            "dominant_type": types.most_common(1)[0][0] if types else None,
            "risk_levels": campaign["risk_levels"], "decisions": campaign["decisions"],
            "indicators": [{"kind": i["kind"], "label": i["label"], "analyses": i.get("jobs", 0)} for i in campaign["shared_indicators"][:5]],
            "needs": campaign["needs"],
        })
    return cards


def overview(owner: str | None, include_reports: bool) -> dict:
    g = graph_service.build(owner, include_reports)
    with connect() as c:
        where, args = _job_filter(owner)
        totals = dict(c.execute(
            f"""SELECT coalesce(j.result->'risk_assessment'->>'risk_level','insufficient_evidence'), count(*)
                FROM analysis_jobs j WHERE j.status='succeeded' {where} GROUP BY 1""", args).fetchall())
        in_progress = c.execute(f"SELECT count(*) FROM analysis_jobs j WHERE j.status IN ('queued','running') {where}", args).fetchone()[0]
        open_cases = c.execute("SELECT count(*) FROM cases WHERE status='open'" + (" AND owner=%s" if owner else ""), (owner,) if owner else ()).fetchone()[0]
        decisions = _decisions(c, owner)
        reports = _reports(c) if include_reports else None
        out = {
            "generated_at": datetime.now(timezone.utc).isoformat(), "period_days": PERIOD_DAYS,
            "scope": "all" if include_reports else "mine",
            "kpis": {
                "analyses": sum(totals.values()), "by_level": {level: totals.get(level, 0) for level in LEVELS},
                "in_progress": in_progress, "open_cases": open_cases, "decided": sum(decisions.values()),
                "confirmed_fraud": decisions.get("confirmed_fraud", 0),
                "reused_indicators": graph_service.summary(g)["indicators_reused"],
                "reports_new": (reports or {}).get("by_status", {}).get("new", 0) if reports else None,
            },
            "trend": _trend(c, owner, PERIOD_DAYS), "heatmap": _heatmap(c, owner, PERIOD_DAYS),
            "scam_types": _scam_types(c, owner, PERIOD_DAYS), "sources": _sources(c, owner, PERIOD_DAYS),
            "decisions": decisions, "reports": reports, "hubs": graph_service.hubs(g, 8),
            "campaigns": _campaign_cards(c, g),
            "meaning": ("Counts and patterns from stored analyses. A shared indicator shows reuse, not who is behind it; "
                        "a proposed campaign needs an analyst to confirm it."),
        }
    return out
