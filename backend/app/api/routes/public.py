"""Public Check page: no sign-in, nothing stored except anonymous counts.

Same analysis as the investigator workflow, minus everything that persists or reaches out: no job record, no
saved evidence (uploads use a temp file that is deleted), no live link checks. The answer is reshaped for a
non-expert: a plain level, the main reasons, and what to do.
"""
import asyncio
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool

from app.api.deps import client_ip, current_user
from app.api.routes.analyze import _run
from app.core.config import settings
from app.core.ratelimit import rate_limit
from app.services import audit_store, identifier_check, media_limits, public_store, result_cache, url_insights
from app.services.file_ingestion import UploadRejected, read_limited, reject_oversized_request, stored_upload

router = APIRouter()


class PublicText(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["message", "url", "email", "transcript"]
    text: str = Field(min_length=1)


class PublicEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event: Literal["report_opened", "report_copied", "feedback_false_alarm", "feedback_missed"]
    kind: str | None = None
    risk_level: str | None = None
    scam_type: str | None = None


def citizen_view(result: dict) -> dict:
    """The parts of an analysis a visitor needs. Never says 'safe'."""
    assessment = result["risk_assessment"]
    intent = None
    prediction = ((result.get("components") or {}).get("intent") or {}).get("predictions", [{}])[0]
    if prediction.get("label") and prediction["label"] not in ("Legitimate / Benign", "General Spam / Telemarketing"):
        intent = prediction["label"]
    media = result.get("media") or {}
    reasons = assessment["reasons"][:5]
    checks, trusted_owner = [], None
    if result.get("kind") == "url":
        urls = [i.get("normalized") or i.get("value") for i in result.get("observed_indicators", []) if i.get("type") == "url"]
        target = urls[0] if urls else (result.get("text") or "").strip().split()[0:1]
        target = target if isinstance(target, str) else (target[0] if target else "")
        if target:
            insight = url_insights.analyse(target)
            checks, trusted_owner = insight["checks"], insight["owner"]
            if assessment["risk_level"] == "insufficient_evidence":
                flagged = [c for c in checks if c["status"] in ("warn", "note") and c["label"] != "Whose domain"]
                reasons = [
                    ("Only the domain name was recognised. The page itself was not inspected."
                     if trusted_owner else
                     "No sign of imitation or an odd address, but we cannot tell who runs this site.")
                ] + [c["detail"] for c in flagged]
    return {
        "level": assessment["risk_level"],
        "reasons": reasons,
        "score": assessment.get("score"),
        "recommended_action": assessment.get("recommended_action"),
        "engine_version": assessment.get("engine_version"),
        "checks": checks,
        "trusted_owner": trusted_owner,
        "scam_type": intent,
        "kind": result.get("kind"),
        "indicators": [{"type": i["type"], "value": i["value"]} for i in result.get("observed_indicators", [])][:20],
        "qr_codes": [{"kind": c["kind"], "payload": c["payload"]} for c in (media.get("qr") or {}).get("codes", [])][:10],
        "header_flags": [f["detail"] for f in (media.get("headers") or {}).get("flags", []) if f["code"] != "no_dkim_signature"][:6],
        "limitations": assessment["limitations"],
        # which kinds of evidence fired, so a client can say "language rules + model" without exposing internals
        "evidence": [{"source": s["source"], "family": s["family"], "strength": s["strength"]}
                     for s in assessment.get("signals", [])][:12],
        "review_required": bool(result.get("review_required")),
        "stored": False,
    }


def _finish(result: dict, kind: str) -> dict:
    view = citizen_view(result)
    public_store.record("check", kind, view["level"], view["scam_type"])
    return view


async def _checked_view(kind: str, text: str) -> dict:
    """The citizen answer for a text or link: from the short in-memory cache, else analysed with a time limit."""
    cache_key = result_cache.key(kind, text)
    cached = result_cache.get(cache_key)
    if cached is not None:
        return cached
    try:
        result = await asyncio.wait_for(run_in_threadpool(_run, {"kind": kind, "text": text}), settings.analysis_timeout_seconds)
    except asyncio.TimeoutError:
        raise HTTPException(504, "The check took too long. Please try again.")
    view = citizen_view(result)
    result_cache.put(cache_key, view)
    return view


@router.post("/public/check", dependencies=[Depends(rate_limit)])
async def public_check(request: Request) -> dict:
    if not settings.public_check_enabled:
        raise HTTPException(404, "Not found")
    try:
        reject_oversized_request(request)
        if request.headers.get("content-type", "").startswith("multipart/form-data"):
            upload = (await request.form()).get("file")
            if upload is None or not hasattr(upload, "read"):
                raise HTTPException(422, "multipart request requires a 'file' part")
            with stored_upload(upload.filename, await read_limited(upload)) as (kind, path):
                try:
                    result = await media_limits.run_bounded(_run, {"kind": kind, "path": path}, timeout=settings.media_timeout_seconds)
                except media_limits.MediaBusy as busy:
                    raise HTTPException(503, str(busy), headers={"Retry-After": "30"})
                except asyncio.TimeoutError:
                    raise HTTPException(504, "The file took too long to check. Try a smaller or shorter file.")
                return _finish(result, kind)
    except UploadRejected as error:
        raise HTTPException(error.status, str(error))
    try:
        body = PublicText.model_validate(await request.json())
    except (ValidationError, ValueError) as error:
        raise HTTPException(422, f"Invalid request: {type(error).__name__}")
    if len(body.text) > settings.max_text_chars:
        raise HTTPException(413, f"text exceeds {settings.max_text_chars} characters")
    view = await _checked_view(body.kind, body.text)
    public_store.record("check", body.kind, view["level"], view["scam_type"])
    return view


class BatchItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["message", "url"]
    text: str = Field(min_length=1, max_length=2000)


class BatchIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[BatchItem] = Field(min_length=1, max_length=25)


@router.post("/public/check-batch", dependencies=[Depends(rate_limit)])
async def public_check_batch(request: Request) -> dict:
    """Up to 25 short messages or links in one request (inbox scan, link lists). One rate-limit hit, nothing stored."""
    if not settings.public_check_enabled:
        raise HTTPException(404, "Not found")
    try:
        body = BatchIn.model_validate(await request.json())
    except (ValidationError, ValueError) as error:
        raise HTTPException(422, f"Invalid request: {type(error).__name__}")
    results = []
    try:
        # One budget for the whole request, so 25 slow items cannot hold a worker for 25 times the single-check limit.
        async with asyncio.timeout(settings.batch_timeout_seconds):
            for item in body.items:
                view = await _checked_view(item.kind, item.text)
                results.append(
                    {k: view[k] for k in ("level", "score", "reasons", "scam_type", "kind", "evidence", "recommended_action")})
    except TimeoutError:
        raise HTTPException(504, "The batch took too long. Send fewer items.")
    public_store.record("check", "message", max((r["level"] for r in results), key=("insufficient_evidence", "low", "medium", "high").index), None)
    return {"results": results}


class LookupIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["phone", "sender", "upi"]
    value: str = Field(min_length=2, max_length=80)
    claim: Literal["none", "bank", "police_or_government", "courier", "prize_or_job", "family_or_friend"] = "none"


@router.post("/public/lookup", dependencies=[Depends(rate_limit)])
async def public_lookup(request: Request) -> dict:
    """Checks the form of a phone number, SMS sender ID or UPI ID against what it claims to be. Nothing is stored."""
    if not settings.public_check_enabled:
        raise HTTPException(404, "Not found")
    try:
        body = LookupIn.model_validate(await request.json())
    except (ValidationError, ValueError) as error:
        raise HTTPException(422, f"Invalid request: {type(error).__name__}")
    result = identifier_check.lookup(body.kind, body.value, body.claim)
    public_store.record("check", None, result["level"], None)
    return result


class ReportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    consent: Literal[True]   # the visitor must tick the box; anything else is refused
    kind: str | None = Field(default=None, max_length=30)
    risk_level: str | None = Field(default=None, max_length=30)
    scam_type: str | None = Field(default=None, max_length=60)
    incident_when: str = Field(default="", max_length=public_store.LIMITS["incident_when"])
    channel: str = Field(default="", max_length=public_store.LIMITS["channel"])
    amount_lost: str = Field(default="", max_length=public_store.LIMITS["amount_lost"])
    details: str = Field(default="", max_length=public_store.LIMITS["details"])
    indicators: list[str] = Field(default_factory=list, max_length=public_store.MAX_INDICATORS)
    contact: str = Field(default="", max_length=public_store.LIMITS["contact"])
    reporter_type: Literal["", "citizen", "student", "government_employee", "organisation", "other"] = ""


class ReportUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["new", "reviewing", "forwarded", "closed"] | None = None
    admin_note: str | None = Field(default=None, max_length=public_store.LIMITS["admin_note"])


@router.post("/public/report", status_code=201, dependencies=[Depends(rate_limit)])
async def public_report(request: Request) -> dict:
    """The visitor chooses to send an incident report to this system's administrators (the district office).
    It is not a police complaint; the response says so and repeats where to file one."""
    if not settings.public_check_enabled:
        raise HTTPException(404, "Not found")
    try:
        body = ReportIn.model_validate(await request.json())
    except (ValidationError, ValueError) as error:
        raise HTTPException(422, f"Invalid request: {type(error).__name__}")
    try:
        reference = public_store.create_report(body.model_dump(exclude={"consent"}))
    except Exception as error:  # noqa: BLE001
        raise HTTPException(503, f"Could not save the report: {type(error).__name__}")
    public_store.record("report_sent", body.kind, body.risk_level, body.scam_type)
    return {"reference": reference,
            "notice": "Received by the administrators of this system. This is not a police complaint: also call 1930 or report at cybercrime.gov.in."}


@router.get("/reports")
async def list_reports(status: str | None = None, user: dict = Depends(current_user)) -> list[dict]:
    if user["role"] != "admin":
        raise HTTPException(403, "Administrators only")
    try:
        public_store.ensure_schema()
        return public_store.list_reports(status)
    except Exception as error:  # noqa: BLE001
        raise HTTPException(503, f"Reports unavailable: {type(error).__name__}")


@router.patch("/reports/{report_id}")
async def update_report(report_id: int, request: Request, user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(403, "Administrators only")
    try:
        body = ReportUpdate.model_validate(await request.json())
    except (ValidationError, ValueError) as error:
        raise HTTPException(422, f"Invalid request: {type(error).__name__}")
    try:
        found = public_store.update_report(report_id, body.status, body.admin_note)
    except Exception as error:  # noqa: BLE001
        raise HTTPException(503, f"Reports unavailable: {type(error).__name__}")
    if not found:
        raise HTTPException(404, "Report not found")
    audit_store.record(user["username"], "report.update", {"report": report_id, "status": body.status}, client_ip(request))
    return {"id": report_id, "status": body.status}


@router.post("/public/event", status_code=204, dependencies=[Depends(rate_limit)])
async def public_event(request: Request) -> None:
    """Counts what a visitor did next (opened or copied the report). Only categories are accepted."""
    if not settings.public_check_enabled:
        raise HTTPException(404, "Not found")
    try:
        body = PublicEvent.model_validate(await request.json())
    except (ValidationError, ValueError) as error:
        raise HTTPException(422, f"Invalid request: {type(error).__name__}")
    public_store.record(body.event, body.kind, body.risk_level, body.scam_type)


@router.get("/stats/public-usage")
async def public_usage(days: int = 30, user: dict = Depends(current_user)) -> dict:
    """Anonymous totals for the district office. Administrators only."""
    if user["role"] != "admin":
        raise HTTPException(403, "Administrators only")
    try:
        public_store.ensure_schema()
        return public_store.summary(max(1, min(days, 365)))
    except Exception as error:  # noqa: BLE001
        raise HTTPException(503, f"Statistics unavailable: {type(error).__name__}")


# --- report tracking (public) -------------------------------------------------------------------

@router.get("/public/report/{reference}", dependencies=[Depends(rate_limit)])
async def track_report(reference: str) -> dict:
    """Lets a citizen see the status of a report they sent. Status and dates only."""
    if not settings.public_check_enabled:
        raise HTTPException(404, "Not found")
    try:
        found = public_store.track_report(reference)
    except Exception as error:  # noqa: BLE001
        raise HTTPException(503, f"Tracking unavailable: {type(error).__name__}")
    if found is None:
        raise HTTPException(404, "No report found with that reference")
    return found


# --- advisories: the office warns the public ----------------------------------------------------

class AdvisoryTranslation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(default="", max_length=public_store.ADVISORY_LIMITS["title"])
    body: str = Field(default="", max_length=public_store.ADVISORY_LIMITS["body"])


class AdvisoryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    severity: Literal["info", "warning", "urgent"] = "info"
    title: str = Field(min_length=3, max_length=public_store.ADVISORY_LIMITS["title"])
    body: str = Field(min_length=10, max_length=public_store.ADVISORY_LIMITS["body"])
    hi: AdvisoryTranslation | None = None
    gu: AdvisoryTranslation | None = None


class AdvisoryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    active: bool


def _admin(user: dict) -> None:
    if user["role"] != "admin":
        raise HTTPException(403, "Administrators only")


@router.get("/public/advisories", dependencies=[Depends(rate_limit)])
async def public_advisories() -> list[dict]:
    """Active warnings from the office, newest first. Public: contains no personal data."""
    if not settings.public_check_enabled:
        raise HTTPException(404, "Not found")
    try:
        items = public_store.list_advisories(active_only=True, limit=10)
    except Exception:  # noqa: BLE001
        return []   # a warning banner must never break the page
    return [{k: v for k, v in item.items() if k not in ("created_by", "active")} for item in items]


@router.get("/advisories")
async def list_advisories(user: dict = Depends(current_user)) -> list[dict]:
    _admin(user)
    try:
        return public_store.list_advisories(active_only=False, limit=100)
    except Exception as error:  # noqa: BLE001
        raise HTTPException(503, f"Advisories unavailable: {type(error).__name__}")


@router.post("/advisories", status_code=201)
async def create_advisory(request: Request, user: dict = Depends(current_user)) -> dict:
    _admin(user)
    try:
        body = AdvisoryIn.model_validate(await request.json())
    except (ValidationError, ValueError) as error:
        raise HTTPException(422, f"Invalid request: {type(error).__name__}")
    translations = {lang: getattr(body, lang).model_dump() for lang in public_store.ADVISORY_LANGS if getattr(body, lang)}
    try:
        advisory_id = public_store.create_advisory(user["username"], body.severity, body.title, body.body, translations)
    except Exception as error:  # noqa: BLE001
        raise HTTPException(503, f"Could not save the advisory: {type(error).__name__}")
    audit_store.record(user["username"], "advisory.create", {"advisory": advisory_id, "severity": body.severity}, client_ip(request))
    return {"id": advisory_id}


@router.patch("/advisories/{advisory_id}")
async def update_advisory(advisory_id: int, request: Request, user: dict = Depends(current_user)) -> dict:
    _admin(user)
    try:
        body = AdvisoryUpdate.model_validate(await request.json())
    except (ValidationError, ValueError) as error:
        raise HTTPException(422, f"Invalid request: {type(error).__name__}")
    if not public_store.set_advisory_active(advisory_id, body.active):
        raise HTTPException(404, "Advisory not found")
    audit_store.record(user["username"], "advisory.update", {"advisory": advisory_id, "active": body.active}, client_ip(request))
    return {"id": advisory_id, "active": body.active}


@router.delete("/advisories/{advisory_id}", status_code=204)
async def delete_advisory(advisory_id: int, request: Request, user: dict = Depends(current_user)) -> None:
    _admin(user)
    if not public_store.delete_advisory(advisory_id):
        raise HTTPException(404, "Advisory not found")
    audit_store.record(user["username"], "advisory.delete", {"advisory": advisory_id}, client_ip(request))


# --- trends and export for the office -----------------------------------------------------------

@router.get("/stats/report-trends")
async def report_trends(weeks: int = 12, user: dict = Depends(current_user)) -> dict:
    _admin(user)
    try:
        return public_store.report_trends(max(1, min(weeks, 52)))
    except Exception as error:  # noqa: BLE001
        raise HTTPException(503, f"Trends unavailable: {type(error).__name__}")


@router.get("/reports/export.csv")
async def export_reports(request: Request, user: dict = Depends(current_user)) -> Response:
    """All reports as a spreadsheet for the district office. Contains contact details, so it is audited."""
    _admin(user)
    import csv
    import io
    try:
        public_store.ensure_schema()
        rows = public_store.list_reports(None, 5000)
    except Exception as error:  # noqa: BLE001
        raise HTTPException(503, f"Reports unavailable: {type(error).__name__}")
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    columns = ("reference", "created_at", "status", "kind", "risk_level", "scam_type", "channel", "incident_when", "amount_lost", "details", "indicators", "contact", "admin_note")

    def safe(value) -> str:   # spreadsheet formula injection: neutralise cells that start like a formula
        text = "; ".join(map(str, value)) if isinstance(value, list) else str(value if value is not None else "")
        return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text

    writer.writerow(columns)
    for row in rows:
        writer.writerow([safe(row.get(c)) for c in columns])
    audit_store.record(user["username"], "reports.export", {"rows": len(rows)}, client_ip(request))
    return Response(buffer.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="satark-reports.csv"'})
