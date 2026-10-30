"""PostgreSQL storage for user accounts."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

import psycopg

from app.core.database import connect

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY,
  username TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('admin','analyst')),
  token_version INTEGER NOT NULL DEFAULT 0,
  disabled BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL
);
"""
_COLUMNS = ("id", "username", "password_hash", "role", "token_version", "disabled", "created_at")
_schema_ready = False


class UsernameTaken(Exception):
    pass


def ensure_schema() -> None:
    global _schema_ready
    if _schema_ready:
        return
    with connect() as connection:
        connection.execute(SCHEMA)
    _schema_ready = True


def reset_for_tests() -> None:
    global _schema_ready
    _schema_ready = False


def _row(row) -> dict | None:
    return dict(zip(_COLUMNS, row)) if row else None


def create(username: str, password_hash: str, role: str, first_user_is_admin: bool = True) -> dict:
    """Insert a user. When first_user_is_admin, the very first account becomes admin.
    The count and insert share one transaction behind a lock so two simultaneous
    first registrations cannot both become admin."""
    with connect() as connection:
        connection.execute("LOCK TABLE users IN EXCLUSIVE MODE")
        if first_user_is_admin and connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            role = "admin"
        try:
            row = connection.execute(
                f"INSERT INTO users (id,username,password_hash,role,created_at) VALUES (%s,%s,%s,%s,%s) "
                f"RETURNING {','.join(_COLUMNS)}",
                (uuid4(), username, password_hash, role, datetime.now(timezone.utc)),
            ).fetchone()
        except psycopg.errors.UniqueViolation:
            raise UsernameTaken(username)
    return _row(row)


def count() -> int:
    with connect() as connection:
        return connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]


def by_username(username: str) -> dict | None:
    with connect() as connection:
        return _row(connection.execute(
            f"SELECT {','.join(_COLUMNS)} FROM users WHERE username=%s", (username,)).fetchone())


def set_password(username: str, password_hash: str) -> None:
    """Changing the password bumps token_version, which signs out every existing token."""
    with connect() as connection:
        connection.execute(
            "UPDATE users SET password_hash=%s, token_version=token_version+1 WHERE username=%s",
            (password_hash, username))


def set_disabled(username: str, disabled: bool) -> bool:
    with connect() as connection:
        row = connection.execute(
            "UPDATE users SET disabled=%s, token_version=token_version+1 WHERE username=%s RETURNING id",
            (disabled, username)).fetchone()
    return row is not None


def list_users() -> list[dict]:
    with connect() as connection:
        rows = connection.execute(
            f"SELECT {','.join(_COLUMNS)} FROM users ORDER BY created_at").fetchall()
    return [_row(r) for r in rows]
