from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.core.database import check_database
from app.services import ml_service

router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    service: str = "sfic-api"
    version: str = "0.1.0"


@router.get("/live", response_model=HealthResponse)
async def liveness() -> HealthResponse:
    return HealthResponse(status="ok")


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
    }
    return JSONResponse(body, status_code=200 if database_ok and models_ok else 503)
