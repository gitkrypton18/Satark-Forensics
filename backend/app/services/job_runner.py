"""Bounded background dispatcher with durable job state."""
import logging
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

from app.core.config import settings
from app.services import analysis_service, job_store
from app.services.ml_service import MLUnavailable

logger = logging.getLogger("sfic.jobs")
_executor = ThreadPoolExecutor(max_workers=settings.job_max_workers, thread_name_prefix="sfic-analysis")

# Failures worth retrying (resource/availability); bad input (ValueError) fails at once.
TRANSIENT = (MLUnavailable, RuntimeError, OSError)


def _run(job_id: UUID, request: dict) -> None:
    try:
        if not job_store.claim(job_id):
            return
        try:
            job_store.succeed(job_id, analysis_service.run(request))
        except TRANSIENT as error:
            if job_store.retry_or_fail(job_id, type(error).__name__) == "queued":
                submit(job_id, request)
        except Exception as error:
            job_store.fail(job_id, type(error).__name__)
    except Exception:  # the store itself failed; never let the worker thread die silently
        logger.exception("job %s could not be updated", job_id)


def submit(job_id: UUID, request: dict) -> None:
    _executor.submit(_run, job_id, request)


def resume_queued() -> int:
    jobs = job_store.recover()
    for item in jobs:
        submit(item["id"], item["request"])
    return len(jobs)
