from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.config import settings
from app.api.deps import client_ip, current_user
from app.core.ratelimit import rate_limit
from app.services import audit_store, job_runner, job_store
from app.services.file_ingestion import (
    UploadRejected, read_limited, reject_oversized_request, save_durable,
)

router = APIRouter()


class JobTextRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["message", "url", "email", "transcript"]
    text: str = Field(min_length=1)
    # Opt in to live header-only URL checks for this job (also requires the operator to enable them).
    network_checks: bool = False
    source_app: str | None = Field(default=None, max_length=160)
    event_id: str | None = Field(default=None, max_length=80)
    device_event_at_ms: int | None = Field(default=None, ge=0)
    detection_latency_ms: int | None = Field(default=None, ge=0, le=120_000)


# Stored evidence is only ever served back as one of these types. Images and audio preview inline;
# documents are downloads. The type comes from the validated extension, never from the request.
EVIDENCE_TYPES = {
    ".png": ("image/png", True), ".jpg": ("image/jpeg", True), ".jpeg": ("image/jpeg", True),
    ".wav": ("audio/wav", True), ".mp3": ("audio/mpeg", True),
    ".pdf": ("application/pdf", False), ".eml": ("message/rfc822", False),
}


def _public(job: dict) -> dict:
    """Never echo the stored request (it may hold evidence text or a server path). A file job instead
    gets a small `evidence` descriptor pointing at the access-controlled evidence route."""
    visible = {key: str(value) if key == "id" else value for key, value in job.items() if key != "request"}
    request = job.get("request") or {}
    if request.get("path"):
        visible["evidence"] = {"kind": request.get("kind"), "url": f"/api/v1/jobs/{job['id']}/evidence"}
    event = {key: request[key] for key in ("source_app", "event_id", "device_event_at_ms", "detection_latency_ms") if request.get(key) is not None}
    if event:
        visible["device_event"] = event
    return visible


def _unavailable(error: Exception) -> HTTPException:
    return HTTPException(503, f"Job store unavailable: {type(error).__name__}")


@router.post("/jobs", status_code=202, dependencies=[Depends(rate_limit)])
async def create_job(request: Request, user: dict = Depends(current_user),
                     idempotency_key: str | None = Header(default=None, max_length=128)) -> dict:
    try:
        reject_oversized_request(request)
        if request.headers.get("content-type", "").startswith("multipart/form-data"):
            form = await request.form()
            upload = form.get("file")
            if upload is None or not hasattr(upload, "read"):
                raise HTTPException(422, "multipart request requires a 'file' part")
            kind, path, _ = save_durable(upload.filename, await read_limited(upload))
            payload = {"kind": kind, "path": path}
            if str(form.get("network_checks", "")).lower() in ("1", "true", "on"):
                payload["network_checks"] = True
        else:
            try:
                body = JobTextRequest.model_validate(await request.json())
            except (ValidationError, ValueError) as error:
                raise HTTPException(422, f"Invalid request: {type(error).__name__}")
            if len(body.text) > settings.max_text_chars:
                raise HTTPException(413, f"text exceeds {settings.max_text_chars} characters")
            payload = body.model_dump(exclude_defaults=True)
    except UploadRejected as error:
        raise HTTPException(error.status, str(error))
    if not job_runner.has_room(1):
        raise HTTPException(503, "The analysis queue is full. Please try again in a few minutes.", headers={"Retry-After": "60"})
    try:
        job_store.ensure_schema()
        job_id, created = job_store.create(payload, idempotency_key, user["username"])
        audit_store.record(user["username"], "job.submit",
                           {"job": str(job_id), "kind": payload["kind"], "repeat": not created}, client_ip(request))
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


@router.get("/jobs/{job_id}/evidence")
async def get_evidence(job_id: UUID, request: Request, user: dict = Depends(current_user)):
    """The original uploaded file for a job, for its owner and administrators only."""
    try:
        job = job_store.get(job_id)
    except Exception as error:
        raise _unavailable(error)
    if job is None or (job["owner"] != user["username"] and user["role"] != "admin"):
        raise HTTPException(404, "Analysis job not found")
    recorded = (job["request"] or {}).get("path")
    root = Path(settings.upload_dir).resolve()
    path = Path(recorded).resolve() if recorded else None
    media = EVIDENCE_TYPES.get(path.suffix.lower()) if path else None
    if path is None or media is None or not path.is_relative_to(root) or not path.is_file():
        raise HTTPException(404, "No stored evidence for this job")
    audit_store.record(user["username"], "evidence.view", {"job": str(job_id)}, client_ip(request))
    content_type, inline = media
    return FileResponse(
        path, media_type=content_type, filename=f"evidence{path.suffix.lower()}",
        content_disposition_type="inline" if inline else "attachment",
        headers={"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'; sandbox",
                 "Cache-Control": "private, no-store"},
    )
