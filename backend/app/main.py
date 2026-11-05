import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool

from app.api.router import api_router
from app.core.config import settings
from app.core.observability import ObservabilityMiddleware
from app.services import ml_service
from app.services import audit_store, auth_service, auth_store, case_store, public_store, job_runner, job_store, retention

logger = logging.getLogger("sfic")


@asynccontextmanager
async def lifespan(_: FastAPI):
    auth_service.validate_config()  # refuses to start in production without AUTH_SECRET
    if settings.preload_models:
        ok, detail = ml_service.registry_status()
        if ok:
            logger.info("model registry: %s", detail)
            # Load the models and warm the language-id worker now, so the first person to check something is not the one waiting.
            try:
                from app.services import analysis_service
                await run_in_threadpool(analysis_service.run, {"kind": "message", "text": "warm up check of an ordinary message"})
                await run_in_threadpool(analysis_service.run, {"kind": "url", "text": "https://example.org/"})
                logger.info("models warmed")
            except Exception as error:  # noqa: BLE001
                logger.warning("warm-up failed: %s", type(error).__name__)
        else:
            # Stay up so /health/ready reports the failure instead of crash-looping.
            logger.error("model registry unavailable: %s", detail)
        try:
            job_store.ensure_schema()
            auth_store.ensure_schema()
            audit_store.ensure_schema()
            case_store.ensure_schema()
            public_store.ensure_schema()
            auth_service.bootstrap_admin()
            logger.info("resumed %d queued job(s)", job_runner.resume_queued())
            retention.start_background()
        except Exception as error:
            logger.warning("job store unavailable at startup: %s", type(error).__name__)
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
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "Idempotency-Key", "Authorization", "X-Satark-CSRF", "X-Request-ID"],
    expose_headers=["X-Request-ID", "Server-Timing"],
)
app.add_middleware(ObservabilityMiddleware)
app.include_router(api_router, prefix="/api/v1")
