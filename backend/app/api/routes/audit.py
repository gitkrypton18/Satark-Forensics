from fastapi import APIRouter, Depends, HTTPException, Query
import psycopg

from app.api.deps import require_admin
from app.services import audit_store

router = APIRouter()


@router.get("/audit")
def list_audit(
    limit: int = Query(default=100, ge=1, le=500),
    actor: str | None = Query(default=None, max_length=64),
    action: str | None = Query(default=None, max_length=64),
    _: dict = Depends(require_admin),
) -> list[dict]:
    """Administrator-only view of the audit trail, newest first."""
    try:
        audit_store.ensure_schema()
        return audit_store.query(limit, actor, action)
    except (psycopg.Error, RuntimeError) as error:
        raise HTTPException(503, f"Audit store unavailable: {type(error).__name__}")
