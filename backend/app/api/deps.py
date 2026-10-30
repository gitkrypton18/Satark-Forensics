"""Shared FastAPI dependencies: authentication and authorization."""
import psycopg
from fastapi import Depends, Header, HTTPException

from app.services import auth_service, auth_store


def current_user(authorization: str | None = Header(default=None)) -> dict:
    """Resolve the Bearer token to an active user row (checked against the database)."""
    challenge = {"WWW-Authenticate": "Bearer"}
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Authentication required", headers=challenge)
    try:
        auth_store.ensure_schema()
        return auth_service.user_for_token(authorization.split(" ", 1)[1].strip())
    except auth_service.AuthError as error:
        raise HTTPException(error.status, str(error), headers=challenge)
    except (psycopg.Error, RuntimeError) as error:
        raise HTTPException(503, f"Authentication store unavailable: {type(error).__name__}")


def require_admin(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(403, "Administrator role required")
    return user
