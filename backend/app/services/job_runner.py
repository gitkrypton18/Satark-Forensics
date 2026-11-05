"""Bounded background dispatcher with durable job state.

Two limits keep anonymous or bulk work from piling up in memory:
  * at most `job_max_queue` jobs are handed to the worker threads at once (running plus waiting for a thread);
  * new jobs are refused outright when the durable backlog (queued plus running) is already `job_max_backlog`.
A job that does not fit in the in-memory queue simply stays 'queued' in the database and is picked up as capacity frees.
"""
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

from app.core.config import settings
from app.services import analysis_service, job_store
from app.services.ml_service import MLUnavailable

logger = logging.getLogger("sfic.jobs")
_executor = ThreadPoolExecutor(max_workers=settings.job_max_workers, thread_name_prefix="sfic-analysis")

_lock = threading.Lock()
_inflight: set[UUID] = set()        # jobs handed to the executor and not yet finished
_deferred = False                   # True when some queued job did not fit and is waiting in the database

# Failures worth retrying (resource/availability); bad input (ValueError) fails at once.
TRANSIENT = (MLUnavailable, RuntimeError, OSError)


def _release(job_id: UUID) -> None:
    with _lock:
        _inflight.discard(job_id)


def _run(job_id: UUID, request: dict) -> None:
    retried = False
    try:
        if not job_store.claim(job_id):
            return
        try:
            job_store.succeed(job_id, analysis_service.run(request))
        except TRANSIENT as error:
            if job_store.retry_or_fail(job_id, type(error).__name__) == "queued":
                _release(job_id)          # give up the slot, then queue again like any other job
                submit(job_id, request)
                retried = True
        except Exception as error:
            job_store.fail(job_id, type(error).__name__)
    except Exception:  # the store itself failed; never let the worker thread die silently
        logger.exception("job %s could not be updated", job_id)
    finally:
        if not retried:
            _release(job_id)
            _refill()


def submit(job_id: UUID, request: dict) -> bool:
    """Hand a job to the workers. Returns False when the in-memory queue is full: the job then stays queued in the
    database and is dispatched as earlier jobs finish."""
    global _deferred
    with _lock:
        if job_id in _inflight:
            return True
        if len(_inflight) >= settings.job_max_queue:
            _deferred = True
            return False
        _inflight.add(job_id)
    _executor.submit(_run, job_id, request)
    return True


def _refill() -> None:
    """Pull waiting jobs from the database into the freed capacity."""
    global _deferred
    if not _deferred:
        return
    with _lock:
        room = settings.job_max_queue - len(_inflight)
        known = list(_inflight)
    if room <= 0:
        return
    try:
        waiting = job_store.queued(room, known)
    except Exception:  # noqa: BLE001 - the next completion tries again
        logger.exception("could not refill the job queue")
        return
    if len(waiting) < room:
        _deferred = False
    for item in waiting:
        submit(item["id"], item["request"])


def has_room(extra: int = 1) -> bool:
    """False when accepting `extra` more jobs would push the durable backlog past its limit."""
    try:
        depth = job_store.queue_depth()
    except Exception:  # noqa: BLE001 - a store failure is reported by the caller's own database work
        return True
    return sum(depth.values()) + extra <= settings.job_max_backlog


def resume_queued() -> int:
    jobs = job_store.recover()
    for item in jobs:
        submit(item["id"], item["request"])
    return len(jobs)
