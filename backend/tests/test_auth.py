import time
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api.deps import current_user
from app.core.config import settings
from app.main import app
from app.services import auth_service, auth_store, job_store

client = TestClient(app)
PASSWORD = "correct horse battery"


class MemoryUsers:
    """In-memory stand-in for the users table so these tests need no database."""

    def __init__(self):
        self.rows: dict[str, dict] = {}

    def create(self, username, password_hash, role, first_user_is_admin=True):
        if username in self.rows:
            raise auth_store.UsernameTaken(username)
        if first_user_is_admin and not self.rows:
            role = "admin"
        row = {"id": uuid4(), "username": username, "password_hash": password_hash, "role": role,
               "token_version": 0, "disabled": False, "created_at": datetime.now(timezone.utc)}
        self.rows[username] = row
        return dict(row)

    def by_username(self, username):
        row = self.rows.get(username)
        return dict(row) if row else None

    def set_password(self, username, password_hash):
        self.rows[username]["password_hash"] = password_hash
        self.rows[username]["token_version"] += 1

    def set_disabled(self, username, disabled):
        if username not in self.rows:
            return False
        self.rows[username]["disabled"] = disabled
        self.rows[username]["token_version"] += 1
        return True


@pytest.fixture
def users(monkeypatch):
    app.dependency_overrides.pop(current_user, None)  # use the real dependency
    memory = MemoryUsers()
    monkeypatch.setattr(auth_store, "ensure_schema", lambda: None)
    monkeypatch.setattr(auth_store, "create", memory.create)
    monkeypatch.setattr(auth_store, "by_username", memory.by_username)
    monkeypatch.setattr(auth_store, "count", lambda: len(memory.rows))
    monkeypatch.setattr(auth_store, "set_password", memory.set_password)
    monkeypatch.setattr(auth_store, "set_disabled", memory.set_disabled)
    monkeypatch.setattr(auth_store, "list_users", lambda: [dict(r) for r in memory.rows.values()])
    monkeypatch.setattr(settings, "auth_secret", "x" * 40)
    return memory


def register(name, password=PASSWORD):
    return client.post("/api/v1/auth/register", json={"username": name, "password": password})


def login(name, password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"username": name, "password": password})


def bearer(response):
    return {"Authorization": "Bearer " + response.json()["access_token"]}


# --- primitives --------------------------------------------------------------

def test_password_hash_is_salted_and_verifiable():
    first, second = auth_service.hash_password("a password"), auth_service.hash_password("a password")
    assert first != second and first.startswith("pbkdf2_sha256$")
    assert auth_service.verify_password("a password", first)
    assert not auth_service.verify_password("another", first)
    assert not auth_service.verify_password("a password", "garbage")


def test_token_round_trip_and_tampering(monkeypatch):
    monkeypatch.setattr(settings, "auth_secret", "k" * 40)
    user = {"username": "ana", "role": "analyst", "token_version": 3}
    token = auth_service.issue_token(user)
    assert auth_service.decode_token(token)["sub"] == "ana"
    head, body, sig = token.split(".")
    for bad in (f"{head}.{body}.{sig[:-2]}AA", f"{head}.{body}x.{sig}", "not-a-token", ""):
        with pytest.raises(auth_service.AuthError):
            auth_service.decode_token(bad)


def test_expired_token_is_rejected(monkeypatch):
    monkeypatch.setattr(settings, "auth_secret", "k" * 40)
    monkeypatch.setattr(settings, "auth_token_ttl_hours", 0)
    token = auth_service.issue_token({"username": "ana", "role": "analyst", "token_version": 0})
    time.sleep(1.1)
    with pytest.raises(auth_service.AuthError):
        auth_service.decode_token(token)


def test_production_requires_a_strong_secret(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "auth_secret", None)
    with pytest.raises(RuntimeError):
        auth_service.validate_config()
    monkeypatch.setattr(settings, "auth_secret", "short")
    with pytest.raises(RuntimeError):
        auth_service.validate_config()


# --- routes ------------------------------------------------------------------

def test_protected_routes_need_a_token(users):
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.post("/api/v1/analyze", json={"kind": "message", "text": "x"}).status_code == 401
    assert client.get("/api/v1/jobs").status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_first_account_is_admin_then_signup_closes(users):
    first = register("owner")
    assert first.status_code == 201 and first.json()["user"]["role"] == "admin"
    assert register("second").status_code == 403  # AUTH_ALLOW_SIGNUP is off
    assert client.get("/api/v1/auth/me", headers=bearer(first)).json() == {"username": "owner", "role": "admin"}


def test_open_signup_creates_analysts(users, monkeypatch):
    register("owner")
    monkeypatch.setattr(settings, "auth_allow_signup", True)
    assert register("second").json()["user"]["role"] == "analyst"


def test_password_and_username_policy(users, monkeypatch):
    monkeypatch.setattr(settings, "auth_allow_signup", True)
    assert register("owner", "short").status_code == 400
    assert register("bad name!", PASSWORD).status_code == 400
    assert register("ok.user", PASSWORD).status_code == 201
    assert register("ok.user", PASSWORD).status_code == 409


def test_login_failures_are_uniform_and_lock_out(users, monkeypatch):
    register("owner")
    monkeypatch.setattr(settings, "auth_max_failed_logins", 3)
    unknown, wrong = login("nobody"), login("owner", "wrong password!!")
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()  # does not reveal which usernames exist
    login("owner", "wrong password!!")
    login("owner", "wrong password!!")  # third failure for this account
    assert login("owner").status_code == 429  # locked even with the right password


def test_change_password_signs_out_old_tokens(users):
    old = register("owner")
    changed = client.post("/api/v1/auth/change-password", headers=bearer(old),
                          json={"current_password": PASSWORD, "new_password": "a brand new password"})
    assert changed.status_code == 200
    assert client.get("/api/v1/auth/me", headers=bearer(old)).status_code == 401
    assert client.get("/api/v1/auth/me", headers=bearer(changed)).status_code == 200
    assert login("owner").status_code == 401 and login("owner", "a brand new password").status_code == 200


def test_wrong_current_password_is_refused(users):
    old = register("owner")
    r = client.post("/api/v1/auth/change-password", headers=bearer(old),
                    json={"current_password": "nope nope nope", "new_password": "a brand new password"})
    assert r.status_code == 403


def test_admin_manages_users_and_analyst_cannot(users):
    admin = register("owner")
    h = bearer(admin)
    created = client.post("/api/v1/auth/users", headers=h,
                          json={"username": "analyst1", "password": PASSWORD, "role": "analyst"})
    assert created.status_code == 201
    analyst = login("analyst1")
    assert client.get("/api/v1/auth/users", headers=bearer(analyst)).status_code == 403
    assert client.post("/api/v1/auth/users", headers=bearer(analyst),
                       json={"username": "x" * 5, "password": PASSWORD}).status_code == 403
    assert {u["username"] for u in client.get("/api/v1/auth/users", headers=h).json()} == {"owner", "analyst1"}


def test_disabling_a_user_revokes_access_and_admin_cannot_self_disable(users):
    admin = register("owner")
    h = bearer(admin)
    client.post("/api/v1/auth/users", headers=h, json={"username": "analyst1", "password": PASSWORD})
    analyst = login("analyst1")
    assert client.post("/api/v1/auth/users/analyst1/disable", headers=h).status_code == 200
    assert client.get("/api/v1/auth/me", headers=bearer(analyst)).status_code == 401
    assert login("analyst1").status_code == 401
    assert client.post("/api/v1/auth/users/owner/disable", headers=h).status_code == 400
    assert client.post("/api/v1/auth/users/ghost/disable", headers=h).status_code == 404


def test_users_only_see_their_own_jobs(users, monkeypatch):
    admin = register("owner")
    client.post("/api/v1/auth/users", headers=bearer(admin), json={"username": "ana", "password": PASSWORD})
    client.post("/api/v1/auth/users", headers=bearer(admin), json={"username": "ben", "password": PASSWORD})
    ana, ben = login("ana"), login("ben")
    job_id, now = uuid4(), datetime.now(timezone.utc)
    monkeypatch.setattr(job_store, "get", lambda i: {
        "id": job_id, "owner": "ana", "status": "succeeded", "request": {}, "result": {"ok": 1},
        "error": None, "attempts": 1, "created_at": now, "updated_at": now, "started_at": now, "finished_at": now})
    assert client.get(f"/api/v1/jobs/{job_id}", headers=bearer(ana)).status_code == 200
    assert client.get(f"/api/v1/jobs/{job_id}", headers=bearer(ben)).status_code == 404
    assert client.get(f"/api/v1/jobs/{job_id}", headers=bearer(admin)).status_code == 200


# --- real PostgreSQL (opt-in) ------------------------------------------------

import os

TEST_DB = os.environ.get("SFIC_TEST_DATABASE_URL")


@pytest.mark.skipif(not TEST_DB, reason="set SFIC_TEST_DATABASE_URL to run against PostgreSQL")
def test_user_store_against_postgres(monkeypatch):
    from app.core.database import connect

    monkeypatch.setattr(settings, "database_url", TEST_DB)
    auth_store.reset_for_tests()
    auth_store.ensure_schema()
    with connect() as connection:
        connection.execute("DELETE FROM users WHERE username LIKE 'pgtest-%'")
    stamp = uuid4().hex[:8]
    first = auth_store.create(f"pgtest-{stamp}-a", "hash", "analyst")
    second = auth_store.create(f"pgtest-{stamp}-b", "hash", "analyst")
    # The first row ever created is promoted to admin only when the table is empty,
    # so on a shared test database just check the invariant that later ones stay analysts.
    assert second["role"] == "analyst" and first["role"] in ("admin", "analyst")
    with pytest.raises(auth_store.UsernameTaken):
        auth_store.create(f"pgtest-{stamp}-a", "hash", "analyst")
    assert auth_store.set_disabled(f"pgtest-{stamp}-b", True)
    row = auth_store.by_username(f"pgtest-{stamp}-b")
    assert row["disabled"] and row["token_version"] == 1
    auth_store.set_password(f"pgtest-{stamp}-b", "newhash")
    assert auth_store.by_username(f"pgtest-{stamp}-b")["token_version"] == 2
    assert not auth_store.set_disabled("pgtest-missing", True)
    with connect() as connection:
        connection.execute("DELETE FROM users WHERE username LIKE 'pgtest-%'")
