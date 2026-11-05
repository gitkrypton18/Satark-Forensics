"""End-to-end API flow and retention against a real PostgreSQL (opt-in).

Run with SFIC_TEST_DATABASE_URL pointing at a PostgreSQL server (for example the pgvector container from
docker-compose; the role needs CREATEDB). Every test creates its OWN temporary database on that server and
drops it afterwards, so it never reads or modifies existing data, even when pointed at a real instance.
Model inference is stubbed; everything else (auth, cookies, jobs, evidence, audit, retention) runs for real.
"""
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.api.deps import current_user
from app.core.config import settings
from app.main import app
from app.services import analysis_service, audit_store, auth_store, case_store, job_store, retention, risk_fusion

REAL_AUDIT_RECORD = audit_store.record  # the shared fixture replaces it; this flow needs the real one
TEST_DB = os.environ.get("SFIC_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_DB, reason="set SFIC_TEST_DATABASE_URL to run against PostgreSQL")

PASSWORD = "correct horse battery"
CSRF = {"X-Satark-CSRF": "1"}
PNG = b"\x89PNG\r\n\x1a\n" + b"1" * 64


def _with_database(url: str, name: str) -> str:
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, "/" + name, parts.query, parts.fragment))


@pytest.fixture
def db(monkeypatch, tmp_path):
    """A throw-away database, created for this test and dropped afterwards."""
    name = f"sfic_e2e_{uuid4().hex[:10]}"
    with psycopg.connect(_with_database(TEST_DB, "postgres"), autocommit=True, connect_timeout=5) as admin:
        admin.execute(f'CREATE DATABASE "{name}"')
    monkeypatch.setattr(settings, "database_url", _with_database(TEST_DB, name))
    monkeypatch.setattr(settings, "auth_secret", "e" * 40)
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    monkeypatch.setattr(settings, "auth_allow_signup", False)
    app.dependency_overrides.pop(current_user, None)  # real authentication, not the shared fake admin
    monkeypatch.setattr(audit_store, "record", REAL_AUDIT_RECORD)
    for module in (job_store, auth_store, audit_store, case_store):
        module.reset_for_tests()
        module.ensure_schema()

    # Keep the real risk fusion but skip model loading: the stubbed "models" produce no signals.
    def fake_run(request):
        return {"kind": request["kind"], "warnings": [], "safety_notice": "test",
                "risk_assessment": risk_fusion.fuse({"kind": request["kind"], "components": {}}),
                "assessment_status": "research_assessment_review_required",
                "verdict": "unknown_insufficient_evidence"}

    monkeypatch.setattr(analysis_service, "run", fake_run)
    from app.core.database import connect
    try:
        yield connect
    finally:
        with psycopg.connect(_with_database(TEST_DB, "postgres"), autocommit=True, connect_timeout=5) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


def wait_done(client, job_id, headers=None, seconds=20):
    deadline = time.time() + seconds
    while time.time() < deadline:
        job = client.get(f"/api/v1/jobs/{job_id}", headers=headers).json()
        if job["status"] in ("succeeded", "failed"):
            return job
        time.sleep(0.2)
    raise AssertionError("job did not finish")


def admin_client(db):
    # The database is brand new, so the first registration is the administrator.
    client = TestClient(app)
    first = client.post("/api/v1/auth/register", json={"username": "e2e-owner", "password": PASSWORD})
    assert first.status_code == 201 and first.json()["user"]["role"] == "admin"
    return client


def test_full_flow_register_submit_poll_evidence_audit(db):
    client = admin_client(db)
    assert client.get("/api/v1/auth/me").json()["username"] == "e2e-owner"  # cookie only, no header

    # text job
    created = client.post("/api/v1/jobs", json={"kind": "message", "text": "hello"},
                          headers={**CSRF, "Idempotency-Key": "e2e-k1"})
    assert created.status_code == 202
    job = wait_done(client, created.json()["id"])
    assert job["status"] == "succeeded" and job["result"]["risk_assessment"]["risk_level"] == "insufficient_evidence"
    again = client.post("/api/v1/jobs", json={"kind": "message", "text": "hello"},
                        headers={**CSRF, "Idempotency-Key": "e2e-k1"})
    assert again.json()["id"] == created.json()["id"]  # idempotent

    # file job: stored by hash, previewable, owned by the submitter
    uploaded = client.post("/api/v1/jobs", files={"file": ("shot.png", PNG)}, headers=CSRF)
    file_job = wait_done(client, uploaded.json()["id"])
    assert file_job["evidence"]["kind"] == "image"
    evidence = client.get(file_job["evidence"]["url"])
    assert evidence.status_code == 200 and evidence.content == PNG
    assert evidence.headers["content-type"] == "image/png"

    # history lists both; the audit trail recorded the actions
    assert len(client.get("/api/v1/jobs").json()) >= 2
    actions = {row["action"] for row in client.get("/api/v1/audit?limit=200").json()}
    assert {"auth.register", "job.submit", "evidence.view"} <= actions

    # an analyst created by the admin cannot see the admin's jobs or evidence, nor the audit log
    client.post("/api/v1/auth/users", headers=CSRF, json={"username": "e2e-ana", "password": PASSWORD})
    ana = TestClient(app)
    assert ana.post("/api/v1/auth/login", json={"username": "e2e-ana", "password": PASSWORD}).status_code == 200
    assert ana.get(f"/api/v1/jobs/{file_job['id']}").status_code == 404
    assert ana.get(file_job["evidence"]["url"]).status_code == 404
    assert ana.get("/api/v1/audit").status_code == 403
    assert ana.get("/api/v1/jobs").json() == []

    # signing out ends the browser session
    client.post("/api/v1/auth/logout")
    assert client.get("/api/v1/jobs").status_code == 401


def test_disabling_an_account_revokes_its_cookie_immediately(db):
    client = admin_client(db)
    made = client.post("/api/v1/auth/users", headers=CSRF, json={"username": "e2e-ben", "password": PASSWORD})
    assert made.status_code == 201, made.text
    ben = TestClient(app)
    assert ben.post("/api/v1/auth/login", json={"username": "e2e-ben", "password": PASSWORD}).status_code == 200
    assert ben.get("/api/v1/auth/me").status_code == 200
    disabled = client.post("/api/v1/auth/users/e2e-ben/disable", headers=CSRF)
    assert disabled.status_code == 200, disabled.text
    assert ben.get("/api/v1/auth/me").status_code == 401


def test_retention_purges_old_jobs_and_files_but_keeps_shared_files(db, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "upload_retention_days", 30)
    shared, lone = tmp_path / ("1" * 64 + ".png"), tmp_path / ("2" * 64 + ".png")
    shared.write_bytes(PNG)
    lone.write_bytes(PNG)
    old, recent = datetime.now(timezone.utc) - timedelta(days=45), datetime.now(timezone.utc)

    def add(path, finished, owner="e2e-ret"):
        job_id, _ = job_store.create({"kind": "image", "path": str(path)}, None, owner)
        with db() as c:
            c.execute("UPDATE analysis_jobs SET status='succeeded', finished_at=%s WHERE id=%s", (finished, job_id))
        return job_id

    add(lone, old)                 # expired, file unused elsewhere -> deleted
    add(shared, old)               # expired, but...
    keep = add(shared, recent)     # ...still used by a recent job -> file stays
    unrelated = tmp_path.parent / "outside.png"
    unrelated.write_bytes(PNG)
    add(unrelated, old)            # recorded path outside the evidence directory -> never deleted

    summary = retention.purge_expired()
    assert summary["jobs"] == 3 and summary["files"] == 1
    assert not lone.exists() and shared.exists() and unrelated.exists()
    assert job_store.get(keep) is not None
    unrelated.unlink()


def test_deleting_a_job_removes_its_file_only_when_nothing_else_uses_it(db, tmp_path):
    client = admin_client(db)
    first = client.post("/api/v1/jobs", files={"file": ("a.png", PNG)}, headers=CSRF).json()["id"]
    second = client.post("/api/v1/jobs", files={"file": ("b.png", PNG)}, headers=CSRF).json()["id"]  # same bytes, same file
    wait_done(client, first)
    wait_done(client, second)
    (path,) = tmp_path.glob("*.png")
    assert client.delete(f"/api/v1/jobs/{first}", headers=CSRF).status_code == 204
    assert path.exists()                                         # the other job still uses it
    assert client.delete(f"/api/v1/jobs/{second}", headers=CSRF).status_code == 204
    assert not path.exists()                                     # last reference gone


def test_a_file_that_a_job_still_refers_to_is_never_removed(db, tmp_path):
    path = tmp_path / ("3" * 64 + ".png")
    path.write_bytes(PNG)
    job_store.create({"kind": "image", "path": str(path)}, None, "e2e-x")
    with db() as connection:
        assert retention.remove_if_unreferenced(connection, str(path), grace=0) is False
    assert path.exists()


def test_orphan_uploads_are_swept_after_the_grace_period_only(db, tmp_path):
    orphan = tmp_path / ("4" * 64 + ".png")
    orphan.write_bytes(PNG)
    with db() as connection:
        assert retention.sweep_orphans(connection, grace=600) == 0   # too fresh: may be about to be referenced
        assert orphan.exists()
        old = time.time() - 3600
        os.utime(orphan, (old, old))
        assert retention.sweep_orphans(connection, grace=600) == 1
    assert not orphan.exists()


def _analyst(admin, name):
    admin.post("/api/v1/auth/users", headers=CSRF, json={"username": name, "password": PASSWORD})
    client = TestClient(app)
    assert client.post("/api/v1/auth/login", json={"username": name, "password": PASSWORD}).status_code == 200
    job = client.post("/api/v1/jobs", json={"kind": "message", "text": f"note from {name}"}, headers=CSRF).json()["id"]
    wait_done(client, job)
    return client, job


def test_an_admin_linking_two_analysts_jobs_into_one_case_leaks_nothing(db):
    admin = admin_client(db)
    one, one_job = _analyst(admin, "ana-one")
    two, two_job = _analyst(admin, "ana-two")
    made = one.post("/api/v1/cases", json={"title": "Analyst one case"}, headers=CSRF)
    assert made.status_code == 201, made.text
    case = made.json()["id"]
    for job in (one_job, two_job):                               # only an administrator may link someone else's job
        assert admin.post(f"/api/v1/cases/{case}/jobs", json={"job_id": job}, headers=CSRF).status_code == 201

    seen = one.get(f"/api/v1/cases/{case}").json()
    assert [j["id"] for j in seen["jobs"]] == [one_job] and seen["hidden_jobs"] == 1
    assert two.get(f"/api/v1/cases/{case}").status_code == 404   # not their case
    assert two.get(f"/api/v1/jobs/{two_job}/related").json()["cases"] == []   # the other analyst's case title stays hidden
    assert {j["id"] for j in admin.get(f"/api/v1/cases/{case}").json()["jobs"]} == {one_job, two_job}
