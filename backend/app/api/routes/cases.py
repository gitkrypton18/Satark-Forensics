"""Analyst workflow: decisions on a job, related evidence, cases that group jobs, and deleting a job."""
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.api.deps import client_ip, current_user
from app.core.config import settings
from app.core.database import connect
from app.core.ratelimit import rate_limit
from app.services import audit_store, case_store, job_store, retention

router = APIRouter()


class DecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["confirmed_fraud", "suspicious", "not_fraud", "needs_more_information"]
    note: str = Field(default="", max_length=case_store.MAX_NOTE)


class CaseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=case_store.MAX_TITLE)


class CaseUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, min_length=1, max_length=case_store.MAX_TITLE)
    status: Literal["open", "closed"] | None = None


class CaseJob(BaseModel):
    model_config = ConfigDict(extra="forbid")
    job_id: UUID


def _store(call):
    """Run a store call; any database failure is a 503, not a stack trace."""
    try:
        case_store.ensure_schema()
        return call()
    except HTTPException:
        raise
    except Exception as error:  # noqa: BLE001
        raise HTTPException(503, f"Case store unavailable: {type(error).__name__}")


def _own(owner: str, user: dict) -> bool:
    return owner == user["username"] or user["role"] == "admin"


def _job(job_id: UUID, user: dict) -> dict:
    job = _store(lambda: job_store.get(job_id))
    if job is None or not _own(job["owner"] or "", user):
        raise HTTPException(404, "Analysis job not found")  # same answer for "not yours"
    return job


def _case(case_id: UUID, user: dict) -> dict:
    case = _store(lambda: case_store.get_case(case_id))
    if case is None or not _own(case["owner"], user):
        raise HTTPException(404, "Case not found")
    return case


def _body(model, data):
    try:
        return model.model_validate(data)
    except (ValidationError, ValueError) as error:
        raise HTTPException(422, f"Invalid request: {type(error).__name__}")


# --- decisions ---------------------------------------------------------------------------------

@router.post("/jobs/{job_id}/decisions", status_code=201, dependencies=[Depends(rate_limit)])
async def add_decision(job_id: UUID, request: Request, user: dict = Depends(current_user)) -> dict:
    body = _body(DecisionRequest, await request.json())
    job = _job(job_id, user)
    if job["status"] != "succeeded":
        raise HTTPException(409, "A decision can be recorded only after the analysis has finished")
    saved = _store(lambda: case_store.add_decision(job_id, user["username"], body.decision, body.note))
    audit_store.record(user["username"], "decision.add", {"job": str(job_id), "decision": body.decision}, client_ip(request))
    return saved


@router.get("/jobs/{job_id}/decisions")
async def list_decisions(job_id: UUID, user: dict = Depends(current_user)) -> list[dict]:
    _job(job_id, user)
    return _store(lambda: case_store.decisions_for(job_id))


# --- related evidence --------------------------------------------------------------------------

@router.get("/jobs/{job_id}/related")
async def related(job_id: UUID, user: dict = Depends(current_user)) -> dict:
    """Other analyses that contain the same URL, sender, phone number, payment handle or file. Exact matches
    only, limited to the caller's own jobs (administrators see everyone's)."""
    job = _job(job_id, user)
    scope = None if user["role"] == "admin" else user["username"]
    found = _store(lambda: case_store.related_jobs(job_id, job.get("result"), scope))
    return {"job_id": str(job_id), "related": found, "cases": _store(lambda: case_store.cases_for_job(job_id)),
            "meaning": "Exact shared indicators only. A match shows reuse, not who is behind it."}


# --- delete a job and its evidence ------------------------------------------------------------

@router.delete("/jobs/{job_id}", status_code=204, dependencies=[Depends(rate_limit)])
async def delete_job(job_id: UUID, request: Request, user: dict = Depends(current_user)) -> None:
    job = _job(job_id, user)
    if job["status"] in ("queued", "running"):
        raise HTTPException(409, "The analysis is still in progress")
    recorded = (job.get("request") or {}).get("path")

    def remove() -> bool:
        with connect() as connection:
            connection.execute("DELETE FROM analysis_jobs WHERE id=%s", (job_id,))
            if not recorded:
                return False
            path, root = Path(recorded), Path(settings.upload_dir)
            if not retention._inside(root, path):
                return False   # never touch anything outside the evidence directory
            shared = connection.execute("SELECT 1 FROM analysis_jobs WHERE request->>'path'=%s LIMIT 1", (recorded,)).fetchone()
            if shared or not path.is_file():
                return False
            path.unlink()
            return True

    file_removed = _store(remove)
    audit_store.record(user["username"], "job.delete", {"job": str(job_id), "evidence_file_removed": file_removed}, client_ip(request))


# --- cases -------------------------------------------------------------------------------------

@router.post("/cases", status_code=201, dependencies=[Depends(rate_limit)])
async def create_case(request: Request, user: dict = Depends(current_user)) -> dict:
    body = _body(CaseCreate, await request.json())
    created = _store(lambda: case_store.create_case(user["username"], body.title.strip()))
    audit_store.record(user["username"], "case.create", {"case": created["id"]}, client_ip(request))
    return created


@router.get("/cases")
async def list_cases(user: dict = Depends(current_user)) -> list[dict]:
    return _store(lambda: case_store.list_cases(None if user["role"] == "admin" else user["username"]))


@router.get("/cases/{case_id}")
async def get_case(case_id: UUID, user: dict = Depends(current_user)) -> dict:
    return _case(case_id, user)


@router.patch("/cases/{case_id}", dependencies=[Depends(rate_limit)])
async def update_case(case_id: UUID, request: Request, user: dict = Depends(current_user)) -> dict:
    body = _body(CaseUpdate, await request.json())
    _case(case_id, user)
    _store(lambda: case_store.update_case(case_id, body.title.strip() if body.title else None, body.status))
    audit_store.record(user["username"], "case.update", {"case": str(case_id), "status": body.status}, client_ip(request))
    return _case(case_id, user)


@router.delete("/cases/{case_id}", status_code=204, dependencies=[Depends(rate_limit)])
async def delete_case(case_id: UUID, request: Request, user: dict = Depends(current_user)) -> None:
    """Removes the case grouping only; the analyses in it are kept."""
    _case(case_id, user)
    _store(lambda: case_store.delete_case(case_id))
    audit_store.record(user["username"], "case.delete", {"case": str(case_id)}, client_ip(request))


@router.post("/cases/{case_id}/jobs", status_code=201, dependencies=[Depends(rate_limit)])
async def add_job(case_id: UUID, request: Request, user: dict = Depends(current_user)) -> dict:
    body = _body(CaseJob, await request.json())
    _case(case_id, user)
    _job(body.job_id, user)
    _store(lambda: case_store.add_job_to_case(case_id, body.job_id, user["username"]))
    audit_store.record(user["username"], "case.add_job", {"case": str(case_id), "job": str(body.job_id)}, client_ip(request))
    return _case(case_id, user)


@router.delete("/cases/{case_id}/jobs/{job_id}", status_code=204, dependencies=[Depends(rate_limit)])
async def remove_job(case_id: UUID, job_id: UUID, request: Request, user: dict = Depends(current_user)) -> None:
    _case(case_id, user)
    if not _store(lambda: case_store.remove_job_from_case(case_id, job_id)):
        raise HTTPException(404, "That job is not in this case")
    audit_store.record(user["username"], "case.remove_job", {"case": str(case_id), "job": str(job_id)}, client_ip(request))
