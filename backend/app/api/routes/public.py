"""Public Check page: no sign-in, nothing stored except anonymous counts.

Same analysis as the investigator workflow, minus everything that persists or reaches out: no job record, no
saved evidence (uploads use a temp file that is deleted), no live link checks. The answer is reshaped for a
non-expert: a plain level, the main reasons, and what to do.
"""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool

from app.api.deps import client_ip, current_user
from app.api.routes.analyze import _run
from app.core.config import settings
from app.core.ratelimit import rate_limit
from app.services import audit_store, public_store
from app.services.file_ingestion import UploadRejected, read_limited, reject_oversized_request, stored_upload

router = APIRouter()


class PublicText(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["message", "url", "email", "transcript"]
    text: str = Field(min_length=1)


class PublicEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event: Literal["report_opened", "report_copied"]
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
    return {
        "level": assessment["risk_level"],
        "reasons": assessment["reasons"][:5],
        "scam_type": intent,
        "kind": result.get("kind"),
        "indicators": [{"type": i["type"], "value": i["value"]} for i in result.get("observed_indicators", [])][:20],
        "qr_codes": [{"kind": c["kind"], "payload": c["payload"]} for c in (media.get("qr") or {}).get("codes", [])][:10],
        "header_flags": [f["detail"] for f in (media.get("headers") or {}).get("flags", []) if f["code"] != "no_dkim_signature"][:6],
        "limitations": assessment["limitations"],
        "review_required": bool(result.get("review_required")),
        "stored": False,
    }


def _finish(result: dict, kind: str) -> dict:
    view = citizen_view(result)
    public_store.record("check", kind, view["level"], view["scam_type"])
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
                return _finish(await run_in_threadpool(_run, {"kind": kind, "path": path}), kind)
    except UploadRejected as error:
        raise HTTPException(error.status, str(error))
    try:
        body = PublicText.model_validate(await request.json())
    except (ValidationError, ValueError) as error:
        raise HTTPException(422, f"Invalid request: {type(error).__name__}")
    if len(body.text) > settings.max_text_chars:
        raise HTTPException(413, f"text exceeds {settings.max_text_chars} characters")
    return _finish(await run_in_threadpool(_run, {"kind": body.kind, "text": body.text}), body.kind)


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
