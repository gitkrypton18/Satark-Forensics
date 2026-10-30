from typing import Literal

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import current_user, require_admin
from app.core.ratelimit import rate_limit
from app.services import auth_service, auth_store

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


@router.post("/register", status_code=201, dependencies=[Depends(rate_limit)])
def register(body: Credentials) -> dict:
    def create():
        user = auth_service.register(body.username, body.password)
        return {"access_token": auth_service.issue_token(user), "token_type": "bearer",
                "user": auth_service.public(user)}
    return _guard(create)


@router.post("/login", dependencies=[Depends(rate_limit)])
def login(body: Credentials) -> dict:
    return _guard(lambda: auth_service.login(body.username, body.password))


@router.get("/me")
def me(user: dict = Depends(current_user)) -> dict:
    return auth_service.public(user)


@router.post("/logout", status_code=204)
def logout(_: dict = Depends(current_user)) -> Response:
    # Tokens are stateless; the client discards its copy. A password change or an
    # administrator disabling the account revokes every issued token.
    return Response(status_code=204)


@router.post("/change-password", dependencies=[Depends(rate_limit)])
def change_password(body: PasswordChange, user: dict = Depends(current_user)) -> dict:
    return _guard(lambda: auth_service.change_password(user, body.current_password, body.new_password))


# --- administrator ------------------------------------------------------------

@router.get("/users")
def list_users(_: dict = Depends(require_admin)) -> list[dict]:
    return _guard(lambda: [
        {**auth_service.public(u), "disabled": u["disabled"], "created_at": u["created_at"]}
        for u in auth_store.list_users()])


@router.post("/users", status_code=201)
def create_user(body: NewUser, _: dict = Depends(require_admin)) -> dict:
    return _guard(lambda: auth_service.public(
        auth_service.register(body.username, body.password, by_admin=True, role=body.role)))


@router.post("/users/{username}/{action}")
def set_user_state(username: str, action: Literal["disable", "enable"], admin: dict = Depends(require_admin)) -> dict:
    name = username.strip().lower()
    if action == "disable" and name == admin["username"]:
        raise HTTPException(400, "You cannot disable your own account")
    if not _guard(lambda: auth_store.set_disabled(name, action == "disable")):
        raise HTTPException(404, "User not found")
    return {"username": name, "disabled": action == "disable"}
