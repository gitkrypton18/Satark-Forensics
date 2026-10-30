import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.services import ml_service

logger = logging.getLogger("sfic")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.preload_models:
        ok, detail = ml_service.registry_status()
        if ok:
            logger.info("model registry: %s", detail)
        else:
            # Stay up so /health/ready reports the failure instead of crash-looping.
            logger.error("model registry unavailable: %s", detail)
    yield


app = FastAPI(
    title="SFIC API",
    description="Satark Fraud Intelligence & Correlation API",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
app.include_router(api_router, prefix="/api/v1")
