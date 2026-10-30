from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.config import settings
from app.api.deps import current_user
from app.core.ratelimit import rate_limit
from app.services import job_runner, job_store
from app.services.file_ingestion import (
    UploadRejected, read_limited, reject_oversized_request, save_durable,
)

router = APIRouter()


class JobTextRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["message", "url", "email", "transcript"]
    text: str = Field(min_length=1)


def _public(job: dict) -> dict:
    """Never echo the stored request (it may hold evidence text or a server path)."""
    return {key: str(value) if key == "id" else value for key, value in job.items() if key != "request"}


def _unavailable(error: Exception) -> HTTPException:
    return HTTPException(503, f"Job store unavailable: {type(error).__name__}")


@router.post("/jobs", status_code=202, dependencies=[Depends(rate_limit)])
async def create_job(request: Request, user: dict = Depends(current_user),
                     idempotency_key: str | None = Header(default=None, max_length=128)) -> dict:
    try:
        reject_oversized_request(request)
        if request.headers.get("content-type", "").startswith("multipart/form-data"):
            upload = (await request.form()).get("file")
            if upload is None or not hasattr(upload, "read"):
                raise HTTPException(422, "multipart request requires a 'file' part")
            kind, path, _ = save_durable(upload.filename, await read_limited(upload))
            payload = {"kind": kind, "path": path}
        else:
            try:
                body = JobTextRequest.model_validate(await request.json())
            except (ValidationError, ValueError) as error:
                raise HTTPException(422, f"Invalid request: {type(error).__name__}")
            if len(body.text) > settings.max_text_chars:
                raise HTTPException(413, f"text exceeds {settings.max_text_chars} characters")
            payload = body.model_dump()
    except UploadRejected as error:
        raise HTTPException(error.status, str(error))
    try:
        job_store.ensure_schema()
        job_id, created = job_store.create(payload, idempotency_key, user["username"])
        if created:
            job_runner.submit(job_id, payload)
            status = "queued"
        else:  # a repeated idempotency key returns the original job unchanged
            status = (job_store.get(job_id) or {}).get("status", "queued")
    except Exception as error:
        raise _unavailable(error)
    return {"id": str(job_id), "status": status, "status_url": f"/api/v1/jobs/{job_id}"}


@router.get("/jobs")
async def list_jobs(limit: int = Query(default=50, ge=1, le=200), user: dict = Depends(current_user)) -> list[dict]:
    """The caller's recent jobs; administrators see everyone's."""
    try:
        rows = job_store.list_jobs(None if user["role"] == "admin" else user["username"], limit)
    except Exception as error:
        raise _unavailable(error)
    return [{**row, "id": str(row["id"])} for row in rows]


# Not rate limited: clients poll this. A job is visible only to its owner and administrators.
@router.get("/jobs/{job_id}")
async def get_job(job_id: UUID, user: dict = Depends(current_user)) -> dict:
    try:
        job = job_store.get(job_id)
    except Exception as error:
        raise _unavailable(error)
    if job is None or (job["owner"] != user["username"] and user["role"] != "admin"):
        raise HTTPException(404, "Analysis job not found")  # same answer for "not yours"
    return _public(job)
