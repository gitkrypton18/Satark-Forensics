"""Password hashing, signed access tokens and login throttling.

Design adapted from the owner's Trinetra project: PBKDF2-HMAC-SHA256 password
hashes and short-lived HS256 tokens built with the standard library only. Users
live in PostgreSQL; a token carries the user's token_version, so a password
change or an account being disabled signs out every older token.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
import secrets
import threading
import time

from app.core.config import settings
from app.services import auth_store

logger = logging.getLogger("sfic.auth")

_ITERATIONS = 210_000
_USERNAME = re.compile(r"^[a-z0-9][a-z0-9._-]{2,63}$")
ROLES = ("admin", "analyst")


class AuthError(Exception):
    """Carries the HTTP status the route should return."""
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


# --- secret ------------------------------------------------------------------

_ephemeral: bytes | None = None
_lock = threading.Lock()


def validate_config() -> None:
    """Fail fast at startup when production has no signing secret."""
    if settings.app_env == "production" and not settings.auth_secret:
        raise RuntimeError("AUTH_SECRET must be set when APP_ENV=production")
    if settings.auth_secret and len(settings.auth_secret) < 32:
        raise RuntimeError("AUTH_SECRET must be at least 32 characters")
    if settings.app_env == "production":
        # The session cookie carries a signed login; over plain HTTP it would travel readable.
        if not settings.cookie_secure:
            raise RuntimeError("COOKIE_SECURE must be true when APP_ENV=production (serve the site over HTTPS)")
        if not settings.frontend_origin.lower().startswith("https://"):
            logger.warning("FRONTEND_ORIGIN %s is not https; browsers will not send the secure session cookie over it",
                           settings.frontend_origin)


def _secret() -> bytes:
    global _ephemeral
    if settings.auth_secret:
        return settings.auth_secret.encode()
    with _lock:
        if _ephemeral is None:
            _ephemeral = secrets.token_bytes(32)
            logger.warning("AUTH_SECRET is not set; using a random per-process key (tokens end on restart)")
        return _ephemeral


# --- passwords ---------------------------------------------------------------

def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)
    return f"pbkdf2_sha256${_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iterations, salt, expected = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations))
        return hmac.compare_digest(digest.hex(), expected)
    except (ValueError, TypeError):
        return False


_DUMMY_HASH = hash_password("not-a-real-password")


def check_password_policy(password: str) -> None:
    if len(password) < settings.auth_min_password_length:
        raise AuthError(f"Password must be at least {settings.auth_min_password_length} characters")
    if len(password) > 256:
        raise AuthError("Password is too long")


def normalise_username(username: str) -> str:
    username = (username or "").strip().lower()
    if not _USERNAME.match(username):
        raise AuthError("Username must be 3-64 characters: letters, digits, dot, underscore or hyphen")
    return username


# --- tokens ------------------------------------------------------------------

def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(payload: bytes) -> str:
    return _b64(hmac.new(_secret(), payload, hashlib.sha256).digest())


def issue_token(user: dict) -> str:
    now = int(time.time())
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    body = _b64(json.dumps({
        "sub": user["username"], "role": user["role"], "ver": user["token_version"],
        "iat": now, "exp": now + settings.auth_token_ttl_hours * 3600,
    }, separators=(",", ":")).encode())
    signing_input = f"{header}.{body}"
    return f"{signing_input}.{_sign(signing_input.encode())}"


def decode_token(token: str) -> dict:
    try:
        header, body, signature = token.split(".")
        if not hmac.compare_digest(_sign(f"{header}.{body}".encode()), signature):
            raise ValueError("signature")
        if json.loads(_unb64(header)).get("alg") != "HS256":
            raise ValueError("alg")
        claims = json.loads(_unb64(body))
        if int(claims["exp"]) < int(time.time()):
            raise ValueError("expired")
        return claims
    except Exception:
        raise AuthError("Invalid or expired token", 401)


def user_for_token(token: str) -> dict:
    """Validate the token against the database so revoked tokens stop working."""
    claims = decode_token(token)
    user = auth_store.by_username(claims["sub"])
    if user is None or user["disabled"] or user["token_version"] != claims.get("ver"):
        raise AuthError("Invalid or expired token", 401)
    return user


# --- throttling (per username; per-IP limiting is done by the route dependency) -------

_failures: dict[str, list[float]] = {}


def _locked(username: str, record: bool = False) -> bool:
    window = settings.auth_lock_minutes * 60
    with _lock:
        now = time.monotonic()
        recent = [t for t in _failures.get(username, []) if now - t < window]
        if record:
            recent.append(now)
        if recent:
            _failures[username] = recent
        else:
            _failures.pop(username, None)
        return len(recent) >= settings.auth_max_failed_logins


def reset_for_tests() -> None:
    with _lock:
        _failures.clear()


# --- operations --------------------------------------------------------------

def public(user: dict) -> dict:
    return {"username": user["username"], "role": user["role"]}


def register(username: str, password: str, *, by_admin: bool = False, role: str = "analyst") -> dict:
    """Self-registration is allowed for the first account (which becomes admin), or
    when AUTH_ALLOW_SIGNUP is on, or when an administrator creates the account."""
    username = normalise_username(username)
    check_password_policy(password)
    if role not in ROLES:
        raise AuthError("Unknown role")
    if not by_admin and not settings.auth_allow_signup and auth_store.count() > 0:
        raise AuthError("Sign-up is disabled; ask an administrator to create your account", 403)
    try:
        return auth_store.create(username, hash_password(password), role if by_admin else "analyst")
    except auth_store.UsernameTaken:
        raise AuthError("That username is already taken", 409)


def login(username: str, password: str) -> dict:
    username = (username or "").strip().lower()
    if _locked(username):
        raise AuthError("Too many failed attempts; try again later", 429)
    user = auth_store.by_username(username)
    # Always hash, so response time does not reveal whether the username exists.
    valid = verify_password(password, user["password_hash"] if user else _DUMMY_HASH)
    if not user or not valid or user["disabled"]:
        _locked(username, record=True)
        raise AuthError("Invalid username or password", 401)
    return {"access_token": issue_token(user), "token_type": "bearer", "user": public(user)}


def change_password(user: dict, current: str, new: str) -> dict:
    if not verify_password(current, user["password_hash"]):
        raise AuthError("Current password is incorrect", 403)
    check_password_policy(new)
    auth_store.set_password(user["username"], hash_password(new))
    # Token_version changed, so return a fresh token for the current session.
    refreshed = auth_store.by_username(user["username"])
    return {"access_token": issue_token(refreshed), "token_type": "bearer", "user": public(refreshed)}


def bootstrap_admin() -> bool:
    """Create the first administrator from ADMIN_USERNAME/ADMIN_PASSWORD if no users exist."""
    if not (settings.admin_username and settings.admin_password) or auth_store.count() > 0:
        return False
    register(settings.admin_username, settings.admin_password, by_admin=True, role="admin")
    logger.info("bootstrap administrator created")
    return True
