"""Shared FastAPI dependencies: authentication and authorization."""
import psycopg
from fastapi import Depends, HTTPException, Request

from app.core.config import settings
from app.services import auth_service, auth_store

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
CSRF_HEADER = "x-satark-csrf"


def _credentials(request: Request) -> tuple[str | None, str]:
    """(token, source). A bearer header wins over the session cookie."""
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header.split(" ", 1)[1].strip(), "bearer"
    cookie = request.cookies.get(settings.cookie_name)
    return (cookie, "cookie") if cookie else (None, "")


def current_user(request: Request) -> dict:
    """Resolve the session to an active user row (checked against the database).

    Cookie sessions are sent automatically by the browser, so state-changing requests must also
    carry a custom header. A cross-site page cannot add it without a CORS preflight, which this API
    does not allow; SameSite=Strict on the cookie is the first line of defence, this is the second.
    """
    challenge = {"WWW-Authenticate": "Bearer"}
    token, source = _credentials(request)
    if not token:
        raise HTTPException(401, "Authentication required", headers=challenge)
    if source == "cookie" and request.method not in SAFE_METHODS and request.headers.get(CSRF_HEADER) != "1":
        raise HTTPException(403, "Missing CSRF header")
    try:
        auth_store.ensure_schema()
        return auth_service.user_for_token(token)
    except auth_service.AuthError as error:
        raise HTTPException(error.status, str(error), headers=challenge)
    except (psycopg.Error, RuntimeError) as error:
        raise HTTPException(503, f"Authentication store unavailable: {type(error).__name__}")


def require_admin(user: dict = Depends(current_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(403, "Administrator role required")
    return user


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
