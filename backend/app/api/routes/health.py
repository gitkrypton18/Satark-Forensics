from fastapi import APIRouter
from pydantic import BaseModel


router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    service: str = "sfic-api"
    version: str = "0.1.0"


@router.get("/live", response_model=HealthResponse)
async def liveness() -> HealthResponse:
    return HealthResponse(status="ok")


@router.get("/ready", response_model=HealthResponse)
async def readiness() -> HealthResponse:
    # Database connectivity is added here as persistence is introduced; the
    # endpoint is intentionally distinct from liveness from day one.
    return HealthResponse(status="ok")
