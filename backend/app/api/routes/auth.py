from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import _credentials, client_ip, current_user, require_admin
from app.core.config import settings
from app.core.ratelimit import rate_limit
from app.services import audit_store, auth_service, auth_store

router = APIRouter(prefix="/auth")


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class NewUser(Credentials):
    role: Literal["admin", "analyst"] = "analyst"


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


def _guard(call):
    """Translate service/storage errors into HTTP responses."""
    try:
        auth_store.ensure_schema()
        return call()
    except auth_service.AuthError as error:
        raise HTTPException(error.status, str(error))
    except (psycopg.Error, RuntimeError) as error:
        raise HTTPException(503, f"Authentication store unavailable: {type(error).__name__}")


def _session(response: Response, data: dict) -> dict:
    """Start the browser session: an HTTP-only, same-site cookie that scripts on the page cannot read.
    The token is also returned in the body for non-browser API clients."""
    response.set_cookie(
        settings.cookie_name, data["access_token"], max_age=settings.auth_token_ttl_hours * 3600,
        httponly=True, secure=settings.cookie_secure, samesite="strict", path="/",
    )
    return data


@router.post("/register", status_code=201, dependencies=[Depends(rate_limit)])
def register(body: Credentials, request: Request, response: Response) -> dict:
    def create():
        user = auth_service.register(body.username, body.password)
        return {"access_token": auth_service.issue_token(user), "token_type": "bearer",
                "user": auth_service.public(user)}
    data = _guard(create)
    audit_store.record(data["user"]["username"], "auth.register", {"role": data["user"]["role"]}, client_ip(request))
    return _session(response, data)


@router.post("/login", dependencies=[Depends(rate_limit)])
def login(body: Credentials, request: Request, response: Response) -> dict:
    try:
        data = _guard(lambda: auth_service.login(body.username, body.password))
    except HTTPException as error:
        if error.status_code in (401, 429):
            audit_store.record(None, "auth.login_failed",
                               {"username": body.username.strip().lower()[:64], "status": error.status_code}, client_ip(request))
        raise
    audit_store.record(data["user"]["username"], "auth.login", {}, client_ip(request))
    return _session(response, data)


@router.get("/me")
def me(user: dict = Depends(current_user)) -> dict:
    return auth_service.public(user)


@router.post("/logout", status_code=204)
def logout(request: Request) -> Response:
    """Always succeeds and always clears the cookie, even if the session had already expired."""
    token, _ = _credentials(request)
    actor = None
    if token:
        try:
            actor = auth_service.decode_token(token)["sub"]
        except auth_service.AuthError:
            pass
    reply = Response(status_code=204)
    reply.delete_cookie(settings.cookie_name, path="/", httponly=True, secure=settings.cookie_secure, samesite="strict")
    if actor:
        audit_store.record(actor, "auth.logout", {}, client_ip(request))
    return reply


@router.post("/change-password", dependencies=[Depends(rate_limit)])
def change_password(body: PasswordChange, request: Request, response: Response, user: dict = Depends(current_user)) -> dict:
    data = _guard(lambda: auth_service.change_password(user, body.current_password, body.new_password))
    audit_store.record(user["username"], "auth.password_change", {}, client_ip(request))
    return _session(response, data)


# --- administrator ------------------------------------------------------------

@router.get("/users")
def list_users(_: dict = Depends(require_admin)) -> list[dict]:
    return _guard(lambda: [
        {**auth_service.public(u), "disabled": u["disabled"], "created_at": u["created_at"]}
        for u in auth_store.list_users()])


@router.post("/users", status_code=201)
def create_user(body: NewUser, request: Request, admin: dict = Depends(require_admin)) -> dict:
    created = _guard(lambda: auth_service.public(
        auth_service.register(body.username, body.password, by_admin=True, role=body.role)))
    audit_store.record(admin["username"], "user.create", {"target": created["username"], "role": created["role"]}, client_ip(request))
    return created


@router.post("/users/{username}/{action}")
def set_user_state(username: str, action: Literal["disable", "enable"], request: Request,
                   admin: dict = Depends(require_admin)) -> dict:
    name = username.strip().lower()
    if action == "disable" and name == admin["username"]:
        raise HTTPException(400, "You cannot disable your own account")
    if not _guard(lambda: auth_store.set_disabled(name, action == "disable")):
        raise HTTPException(404, "User not found")
    audit_store.record(admin["username"], f"user.{action}", {"target": name}, client_ip(request))
    return {"username": name, "disabled": action == "disable"}
