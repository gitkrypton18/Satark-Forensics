from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from fastapi import Depends, HTTPException

from app.api.deps import current_user
from app.core.config import settings
from app.core.database import check_database
from app.core.observability import metrics
from app.services import job_store, ml_service, result_cache

router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    service: str = "sfic-api"
    version: str = "0.1.0"
    demo_mode: bool = False     # true when the data on screen is synthetic demonstration data


@router.get("/live", response_model=HealthResponse)
async def liveness() -> HealthResponse:
    return HealthResponse(status="ok", demo_mode=settings.demo_mode)


@router.get("/ready")
def readiness():
    database_ok, database_detail = check_database()
    models_ok, models_detail = ml_service.registry_status()
    body = {
        "status": "ok" if database_ok and models_ok else "unavailable",
        "service": "sfic-api",
        "version": "0.1.0",
        "checks": {
            "database": {"ok": database_ok, "detail": database_detail},
            "model_registry": {"ok": models_ok, "detail": models_detail},
        },
        "capabilities": ml_service.capabilities() if models_ok else {},
    }
    return JSONResponse(body, status_code=200 if database_ok and models_ok else 503)


@router.get("/metrics")
def operator_metrics(user: dict = Depends(current_user)) -> dict:
    """Latency percentiles per route group, status totals and cache use. Administrators only; nothing here is per-person."""
    if user.get("role") != "admin":
        raise HTTPException(403, "Administrator only")
    try:
        queue = job_store.queue_depth()
    except Exception:  # noqa: BLE001
        queue = None
    return {**metrics.snapshot(), "result_cache": result_cache.stats(), "job_queue_depth": queue}
