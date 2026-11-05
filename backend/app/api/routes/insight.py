"""Graph, copilot, bulk dataset ingest and case report routes (signed-in), plus the public help bot."""
import csv
import io
import json
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool

from app.api.deps import client_ip, current_user
from app.api.routes.cases import _case, _job, _store
from app.core.config import settings
from app.core.ratelimit import rate_limit
from app.services import audit_store, case_report, case_store, copilot_llm, copilot_service, graph_service, help_bot, incident_report, insight_service, intel_report, job_runner, job_store

router = APIRouter()
BULK_MAX_BYTES, BULK_MAX_ROWS = 2_000_000, 200
KINDS = ("message", "url", "email", "transcript")


def _scope(user: dict, scope: str) -> tuple[str | None, bool]:
    """(owner filter, include citizen reports). Only administrators may widen the scope."""
    if scope == "all":
        if user["role"] != "admin":
            raise HTTPException(403, "Administrators only")
        return None, True
    return user["username"], False


def _owner(user: dict) -> str | None:
    return None if user["role"] == "admin" else user["username"]


async def _json(request: Request, model):
    try:
        return model.model_validate(await request.json())
    except (ValidationError, ValueError) as error:
        raise HTTPException(422, f"Invalid request: {type(error).__name__}")


# --- overview and intelligence aggregates -----------------------------------------------------------------

@router.get("/insight/overview")
async def insight_overview(scope: Literal["mine", "all"] = "mine", user: dict = Depends(current_user)) -> dict:
    owner, reports = _scope(user, scope)
    return await run_in_threadpool(lambda: _store(lambda: insight_service.overview(owner, reports)))


@router.get("/insight/report.pdf")
async def insight_report_pdf(request: Request, scope: Literal["mine", "all"] = "mine", user: dict = Depends(current_user)) -> Response:
    owner, reports = _scope(user, scope)
    data = await run_in_threadpool(lambda: _store(lambda: insight_service.overview(owner, reports)))
    pdf = await run_in_threadpool(lambda: intel_report.build_pdf(data, settings.demo_mode))
    audit_store.record(user["username"], "insight.report", {"scope": scope}, client_ip(request))
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="intelligence-report.pdf"',
                                                                 "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


def _finished_job(job_id: UUID, user: dict) -> dict:
    job = _job(job_id, user)
    if job["status"] != "succeeded":
        raise HTTPException(409, "The analysis has not finished")
    return job


@router.get("/jobs/{job_id}/manifest")
async def job_manifest(job_id: UUID, user: dict = Depends(current_user)) -> dict:
    """SHA-256 hashes of the stored request and result (and the original file, if any), so a later copy can be checked against them."""
    job = _finished_job(job_id, user)
    return _store(lambda: incident_report.manifest(job, case_store.decisions_for(job_id)))


@router.get("/jobs/{job_id}/report.pdf")
async def job_report_pdf(job_id: UUID, request: Request, user: dict = Depends(current_user)) -> Response:
    job = _finished_job(job_id, user)
    scope = None if user["role"] == "admin" else user["username"]

    def build() -> bytes:
        found = case_store.related_jobs(job_id, job.get("result"), scope)
        return incident_report.build_pdf(job, case_store.decisions_for(job_id), len(found))

    pdf = await run_in_threadpool(lambda: _store(build))
    audit_store.record(user["username"], "incident.report", {"job": str(job_id)}, client_ip(request))
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="incident-{str(job_id)[:8]}.pdf"',
                                                                 "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


# --- graph ----------------------------------------------------------------------------------------------

@router.get("/graph/overview")
async def graph_overview(scope: Literal["mine", "all"] = "mine", user: dict = Depends(current_user)) -> dict:
    owner, reports = _scope(user, scope)
    g = _store(lambda: graph_service.build(owner, reports))
    return {"summary": graph_service.summary(g), "hubs": graph_service.hubs(g), "campaigns": graph_service.campaigns(g),
            "graph": graph_service.overview(g), "scope": scope,
            "meaning": "Links show reuse of the same indicator, not who is behind it. Linked groups are proposals for an analyst to confirm."}


@router.get("/graph/ego")
async def graph_ego(entity: str = Query(min_length=1, max_length=300), depth: int = 2, scope: Literal["mine", "all"] = "mine",
                    user: dict = Depends(current_user)) -> dict:
    owner, reports = _scope(user, scope)
    g = _store(lambda: graph_service.build(owner, reports))
    return graph_service.ego(g, entity, depth)


class TreeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    entity: str = Field(min_length=1, max_length=300)
    depth: int = Field(default=2, ge=1, le=3)


@router.post("/graph/tree", dependencies=[Depends(rate_limit)])
async def graph_tree(request: Request, user: dict = Depends(current_user)) -> dict:
    body = await _json(request, TreeRequest)
    tree = await run_in_threadpool(lambda: _store(lambda: copilot_service.build_tree(_owner(user), body.entity, body.depth)))
    audit_store.record(user["username"], "graph.tree", {"found": tree["found"], "llm": bool(tree.get("annotated"))}, client_ip(request))
    return tree


# --- copilot --------------------------------------------------------------------------------------------

class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=copilot_service.MAX_Q)
    language: Literal["en", "hi", "gu"] = "en"
    context: str | None = Field(default=None, max_length=300)    # the job id or graph node the person has open


@router.post("/copilot/query", dependencies=[Depends(rate_limit)])
async def copilot_query(request: Request, user: dict = Depends(current_user)) -> dict:
    body = await _json(request, AskRequest)
    env = await run_in_threadpool(lambda: _store(lambda: copilot_service.ask(user["username"], _owner(user), body.question, body.language, body.context)))
    audit_store.record(user["username"], "copilot.query", {"intent": env.get("intent"), "mode": env.get("mode")}, client_ip(request))
    env["suggestions"] = env.get("suggestions") or copilot_service.SUGGESTIONS
    return env


@router.get("/copilot/status")
async def copilot_status(user: dict = Depends(current_user)) -> dict:
    info = copilot_llm.status()
    return {"llm_enabled": info["enabled"], "providers": info["order"], "usage": info["usage"] if user["role"] == "admin" else {},
            "note": "With no key or with the layer off, every answer comes from fixed database queries."}


@router.delete("/copilot/memory", status_code=204)
async def copilot_forget(user: dict = Depends(current_user)) -> None:
    copilot_service.clear_memory(user["username"])


# --- public help bot (no sign-in, no model, nothing stored) ----------------------------------------------

class HelpRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=400)
    language: Literal["en", "hi", "gu"] = "en"


@router.post("/public/help", dependencies=[Depends(rate_limit)])
async def public_help(request: Request) -> dict:
    if not settings.public_check_enabled:
        raise HTTPException(404, "Not found")
    body = await _json(request, HelpRequest)
    return help_bot.ask(body.question, body.language)


@router.get("/public/help/suggestions")
async def public_help_suggestions(language: Literal["en", "hi", "gu"] = "en") -> list[str]:
    if not settings.public_check_enabled:
        raise HTTPException(404, "Not found")
    return help_bot.suggestions(language)


# --- bulk dataset ingest --------------------------------------------------------------------------------

TEXT_COLUMNS = ("text", "message", "body", "content", "sms", "url", "email")


def parse_bulk(name: str, raw: bytes) -> tuple[list[dict], list[dict]]:
    """(rows, skipped). Accepts CSV (header with a text-like column and optional kind) or JSON (list of strings or objects)."""
    rows, skipped = [], []
    text = raw.decode("utf-8-sig", errors="replace")
    items: list = []
    if name.lower().endswith(".json") or text.lstrip().startswith(("[", "{")):
        data = json.loads(text)
        items = data if isinstance(data, list) else data.get("items", [])
        items = [{"text": i} if isinstance(i, str) else i for i in items if isinstance(i, (str, dict))]
    else:
        reader = csv.DictReader(io.StringIO(text))
        fields = {(f or "").strip().lower(): f for f in (reader.fieldnames or [])}
        column = next((fields[c] for c in TEXT_COLUMNS if c in fields), None)
        if column is None:
            raise ValueError("CSV needs a header with one of: " + ", ".join(TEXT_COLUMNS))
        kind_col = fields.get("kind") or fields.get("type")
        items = [{"text": r.get(column) or "", "kind": (r.get(kind_col) or "") if kind_col else ""} for r in reader]
    for number, item in enumerate(items, start=1):
        value = str(item.get("text") or item.get("url") or item.get("message") or "").strip()
        kind = str(item.get("kind") or item.get("type") or "").strip().lower()
        if not value:
            skipped.append({"row": number, "reason": "empty text"})
        elif len(value) > settings.max_text_chars:
            skipped.append({"row": number, "reason": "text too long"})
        elif len(rows) >= BULK_MAX_ROWS:
            skipped.append({"row": number, "reason": f"over the {BULK_MAX_ROWS}-row limit"})
        else:
            rows.append({"kind": kind if kind in KINDS else ("url" if value.lower().startswith(("http://", "https://")) and " " not in value else "message"), "text": value})
    return rows, skipped


@router.post("/ingest/bulk", status_code=202, dependencies=[Depends(rate_limit)])
async def ingest_bulk(request: Request, user: dict = Depends(current_user)) -> dict:
    form = await request.form()
    upload = form.get("file")
    if upload is None or not hasattr(upload, "read"):
        raise HTTPException(422, "multipart request requires a 'file' part (CSV or JSON)")
    raw = await upload.read(BULK_MAX_BYTES + 1)
    if len(raw) > BULK_MAX_BYTES:
        raise HTTPException(413, f"file exceeds {BULK_MAX_BYTES // 1_000_000} MB")
    try:
        rows, skipped = parse_bulk(upload.filename or "upload", raw)
    except (ValueError, KeyError) as error:
        raise HTTPException(422, f"Could not read the file: {error}")
    if not rows:
        raise HTTPException(422, "No usable rows found")
    title = (str(form.get("title") or "").strip() or f"Dataset {upload.filename or ''} {datetime.now(timezone.utc):%Y-%m-%d %H:%M}")[:case_store.MAX_TITLE]

    if not job_runner.has_room(len(rows)):
        raise HTTPException(503, "The analysis queue is too full for this file. Try a smaller file or wait a few minutes.",
                            headers={"Retry-After": "120"})

    def create() -> dict:
        job_store.ensure_schema()
        case_store.ensure_schema()
        case = case_store.create_case(user["username"], title)
        ids = []
        for row in rows:
            job_id, _ = job_store.create(row, None, user["username"])
            case_store.add_job_to_case(UUID(case["id"]), job_id, user["username"])
            job_runner.submit(job_id, row)
            ids.append(str(job_id))
        return {"case_id": case["id"], "title": title, "accepted": len(ids), "skipped": skipped[:50], "skipped_count": len(skipped), "job_ids": ids}

    out = await run_in_threadpool(lambda: _store(create))
    audit_store.record(user["username"], "ingest.bulk", {"case": out["case_id"], "rows": out["accepted"], "skipped": out["skipped_count"]}, client_ip(request))
    return out


@router.get("/cases/{case_id}/report.pdf")
async def case_report_pdf(case_id: UUID, request: Request, user: dict = Depends(current_user)) -> Response:
    case = _case(case_id, user)
    pdf = await run_in_threadpool(lambda: _store(lambda: case_report.build_pdf(case, _owner(user))))
    audit_store.record(user["username"], "case.report", {"case": str(case_id)}, client_ip(request))
    return Response(pdf, media_type="application/pdf", headers={"Content-Disposition": 'attachment; filename="case-summary.pdf"',
                                                                 "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})
