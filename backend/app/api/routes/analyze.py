from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.core.config import settings
from app.core.ratelimit import rate_limit
from app.services import ml_service, risk_fusion
from app.services.file_ingestion import UploadRejected, read_limited, stored_upload

router = APIRouter()

ASSESSMENT_STATUS = "research_assessment_review_required"
NOTICE = (
    "Research assessment only. A model label such as 'benign' or the absence of a "
    "reputation-feed match is not evidence that content is safe; verdict is "
    "'unknown / insufficient evidence' unless a human reviewer decides otherwise."
)


class TextAnalyzeRequest(BaseModel):
    # extra=forbid: any attempt to pass paths/model options is rejected with 422.
    model_config = ConfigDict(extra="forbid")
    kind: Literal["message", "url", "email", "transcript"]
    text: str = Field(min_length=1)


def _finalize(result: dict) -> dict:
    result["risk_assessment"] = risk_fusion.fuse(result)
    result["assessment_status"] = ASSESSMENT_STATUS
    result["verdict"] = "unknown_insufficient_evidence"
    result["safety_notice"] = NOTICE
    return result


def _run(request: dict) -> dict:
    try:
        return _finalize(ml_service.run_analysis(request))
    except ml_service.MLUnavailable as error:
        raise HTTPException(503, str(error))
    except ValueError as error:
        raise HTTPException(422, str(error))
    except (RuntimeError, OSError, FileNotFoundError) as error:
        raise HTTPException(502, f"Analysis component failed: {type(error).__name__}")


@router.post("/analyze", dependencies=[Depends(rate_limit)])
async def analyze(request: Request) -> dict:
    content_type = request.headers.get("content-type", "")
    if content_type.startswith("multipart/form-data"):
        form = await request.form()
        upload = form.get("file")
        if upload is None or not hasattr(upload, "read"):
            raise HTTPException(422, "multipart request requires a 'file' part")
        data = await read_limited(upload, upload.filename)
        try:
            with stored_upload(upload.filename, data) as (kind, path):
                # Only the server-created temp path and fixed kind are passed on.
                return await _in_thread({"kind": kind, "path": path})
        except UploadRejected as error:
            raise HTTPException(error.status, str(error))
    try:
        body = TextAnalyzeRequest.model_validate(await request.json())
    except (ValidationError, ValueError) as error:
        raise HTTPException(422, f"Invalid request: {type(error).__name__}")
    if len(body.text) > settings.max_text_chars:
        raise HTTPException(413, f"text exceeds {settings.max_text_chars} characters")
    return await _in_thread({"kind": body.kind, "text": body.text})


async def _in_thread(request: dict) -> dict:
    from starlette.concurrency import run_in_threadpool

    return await run_in_threadpool(_run, request)
