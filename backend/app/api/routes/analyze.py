import asyncio
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool

from app.api.deps import client_ip, current_user
from app.core.config import settings
from app.core.ratelimit import rate_limit
from app.services import analysis_service, audit_store, media_limits, ml_service
from app.services.file_ingestion import (
    UploadRejected, read_limited, reject_oversized_request, stored_upload,
)

router = APIRouter()


class TextAnalyzeRequest(BaseModel):
    # extra=forbid: any attempt to pass paths/model options is rejected with 422.
    model_config = ConfigDict(extra="forbid")
    kind: Literal["message", "url", "email", "transcript"]
    text: str = Field(min_length=1)


def _run(request: dict) -> dict:
    try:
        return analysis_service.run(request)
    except ml_service.MLUnavailable as error:
        raise HTTPException(503, str(error))
    except ValueError as error:
        raise HTTPException(422, str(error))
    except (RuntimeError, OSError) as error:
        raise HTTPException(502, f"Analysis component failed: {type(error).__name__}")


@router.post("/analyze", dependencies=[Depends(rate_limit)])
async def analyze(request: Request, user: dict = Depends(current_user)) -> dict:
    audit_store.record(user["username"], "analyze.sync", {}, client_ip(request))
    try:
        reject_oversized_request(request)
        if request.headers.get("content-type", "").startswith("multipart/form-data"):
            upload = (await request.form()).get("file")
            if upload is None or not hasattr(upload, "read"):
                raise HTTPException(422, "multipart request requires a 'file' part")
            with stored_upload(upload.filename, await read_limited(upload)) as (kind, path):
                # Only the server-created temp path and a fixed kind are passed on.
                try:
                    return await media_limits.run_bounded(_run, {"kind": kind, "path": path}, timeout=settings.media_timeout_seconds)
                except media_limits.MediaBusy as busy:
                    raise HTTPException(503, str(busy), headers={"Retry-After": "30"})
                except asyncio.TimeoutError:
                    raise HTTPException(504, "The file took too long to check. Try a smaller or shorter file.")
    except UploadRejected as error:
        raise HTTPException(error.status, str(error))
    try:
        body = TextAnalyzeRequest.model_validate(await request.json())
    except (ValidationError, ValueError) as error:
        raise HTTPException(422, f"Invalid request: {type(error).__name__}")
    if len(body.text) > settings.max_text_chars:
        raise HTTPException(413, f"text exceeds {settings.max_text_chars} characters")
    return await run_in_threadpool(_run, {"kind": body.kind, "text": body.text})
