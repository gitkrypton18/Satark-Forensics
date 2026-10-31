from fastapi import APIRouter

from app.api.routes.analyze import router as analyze_router
from app.api.routes.audit import router as audit_router
from app.api.routes.auth import router as auth_router
from app.api.routes.cases import router as cases_router
from app.api.routes.health import router as health_router
from app.api.routes.insight import router as insight_router
from app.api.routes.jobs import router as jobs_router
from app.api.routes.public import router as public_router

api_router = APIRouter()
api_router.include_router(health_router, prefix="/health", tags=["health"])
api_router.include_router(auth_router, tags=["auth"])
api_router.include_router(jobs_router, tags=["jobs"])
api_router.include_router(cases_router, tags=["cases"])
api_router.include_router(insight_router, tags=["insight"])
api_router.include_router(public_router, tags=["public"])
api_router.include_router(analyze_router, tags=["analyze"])
api_router.include_router(audit_router, tags=["audit"])
