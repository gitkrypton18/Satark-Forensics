"""Decisions, cases, related evidence and job deletion against a real PostgreSQL (opt-in).

Uses the throw-away database fixture from test_e2e_postgres: nothing here touches existing data.
"""
import os

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import analysis_service, case_store, risk_fusion
from test_e2e_postgres import CSRF, PASSWORD, PNG, admin_client, db, wait_done  # noqa: F401  (db is a fixture)

pytestmark = pytest.mark.skipif(not os.environ.get("SFIC_TEST_DATABASE_URL"), reason="set SFIC_TEST_DATABASE_URL to run against PostgreSQL")


@pytest.fixture
def stack(db, monkeypatch):
    case_store.reset_for_tests()
    case_store.ensure_schema()

    def run(request):
        text = request.get("text", "")
        indicators = [{"type": "url", "normalized": word} for word in text.split() if word.startswith("http")]
        result = {"kind": request["kind"], "warnings": [], "observed_indicators": indicators,
                  "risk_assessment": risk_fusion.fuse({"kind": request["kind"], "components": {}}),
                  "verdict": "unknown_insufficient_evidence"}
        if request.get("path"):
            result["media"] = {"file_sha256": "ab" * 32}
        return result

    monkeypatch.setattr(analysis_service, "run", run)
    return admin_client(db)


def submit(client, text, **extra):
    created = client.post("/api/v1/jobs", json={"kind": "message", "text": text, **extra}, headers=CSRF)
    assert created.status_code == 202, created.text
    return wait_done(client, created.json()["id"])


def second_user(client, name="e2e-ana"):
    client.post("/api/v1/auth/users", headers=CSRF, json={"username": name, "password": PASSWORD})
    other = TestClient(app)
    assert other.post("/api/v1/auth/login", json={"username": name, "password": PASSWORD}).status_code == 200
    return other


def test_decisions_are_append_only_validated_and_audited(stack):
    job = submit(stack, "hello http://a.example/")
    url = f"/api/v1/jobs/{job['id']}/decisions"
    assert stack.post(url, headers=CSRF, json={"decision": "not-a-decision"}).status_code == 422
    assert stack.post(url, headers=CSRF, json={"decision": "suspicious", "note": "odd sender", "extra": 1}).status_code == 422
    assert stack.post(url, headers=CSRF, json={"decision": "suspicious", "note": "odd sender"}).status_code == 201
    assert stack.post(url, headers=CSRF, json={"decision": "confirmed_fraud", "note": "bank confirmed"}).status_code == 201
    history = stack.get(url).json()
    assert [d["decision"] for d in history] == ["confirmed_fraud", "suspicious"]   # newest first, nothing overwritten
    assert history[0]["actor"] == "e2e-owner"
    assert "decision.add" in {row["action"] for row in stack.get("/api/v1/audit?limit=50").json()}


def test_decisions_need_csrf_and_a_finished_job_and_ownership(stack):
    job = submit(stack, "hello")
    url = f"/api/v1/jobs/{job['id']}/decisions"
    assert stack.post(url, json={"decision": "suspicious"}).status_code == 403   # cookie session without CSRF header
    other = second_user(stack)
    assert other.post(url, headers=CSRF, json={"decision": "not_fraud"}).status_code == 404
    assert other.get(url).status_code == 404


def test_related_jobs_share_exact_indicators_and_stay_within_the_owner(stack):
    first = submit(stack, "pay now http://scam.example/pay")
    second = submit(stack, "again http://scam.example/pay please")
    submit(stack, "unrelated http://other.example/")
    related = stack.get(f"/api/v1/jobs/{first['id']}/related").json()
    assert [r["id"] for r in related["related"]] == [second["id"]]
    assert related["related"][0]["shared"] == [{"type": "url", "value": "http://scam.example/pay"}]
    other = second_user(stack)
    theirs = submit(other, "mine http://scam.example/pay")
    assert [r["id"] for r in other.get(f"/api/v1/jobs/{theirs['id']}/related").json()["related"]] == []   # cannot see the admin's
    admin_view = stack.get(f"/api/v1/jobs/{first['id']}/related").json()
    assert {r["id"] for r in admin_view["related"]} == {second["id"], theirs["id"]}


def test_same_uploaded_file_is_related(stack):
    a = stack.post("/api/v1/jobs", files={"file": ("a.png", PNG)}, headers=CSRF).json()["id"]
    wait_done(stack, a)
    b = stack.post("/api/v1/jobs", files={"file": ("b.png", PNG)}, headers=CSRF).json()["id"]
    wait_done(stack, b)
    assert b in {r["id"] for r in stack.get(f"/api/v1/jobs/{a}/related").json()["related"]}


def test_case_lifecycle_and_access(stack):
    job = submit(stack, "x http://a.example/")
    case = stack.post("/api/v1/cases", headers=CSRF, json={"title": "  Bank lookalike wave  "}).json()
    assert case["title"] == "Bank lookalike wave" and case["status"] == "open"
    added = stack.post(f"/api/v1/cases/{case['id']}/jobs", headers=CSRF, json={"job_id": job["id"]})
    assert added.status_code == 201 and [j["id"] for j in added.json()["jobs"]] == [job["id"]]
    stack.post(f"/api/v1/cases/{case['id']}/jobs", headers=CSRF, json={"job_id": job["id"]})        # idempotent
    stack.post(f"/api/v1/jobs/{job['id']}/decisions", headers=CSRF, json={"decision": "confirmed_fraud"})
    shown = stack.get(f"/api/v1/cases/{case['id']}").json()
    assert len(shown["jobs"]) == 1 and shown["jobs"][0]["decision"] == "confirmed_fraud"
    assert stack.get(f"/api/v1/jobs/{job['id']}/related").json()["cases"][0]["id"] == case["id"]
    assert stack.get("/api/v1/cases").json()[0]["job_count"] == 1
    closed = stack.patch(f"/api/v1/cases/{case['id']}", headers=CSRF, json={"status": "closed"})
    assert closed.json()["status"] == "closed"
    assert stack.patch(f"/api/v1/cases/{case['id']}", headers=CSRF, json={"status": "weird"}).status_code == 422

    other = second_user(stack)
    assert other.get(f"/api/v1/cases/{case['id']}").status_code == 404
    assert other.get("/api/v1/cases").json() == []
    assert other.post(f"/api/v1/cases/{case['id']}/jobs", headers=CSRF, json={"job_id": job["id"]}).status_code == 404
    mine = other.post("/api/v1/cases", headers=CSRF, json={"title": "theirs"}).json()
    assert other.post(f"/api/v1/cases/{mine['id']}/jobs", headers=CSRF, json={"job_id": job["id"]}).status_code == 404   # not their job

    assert stack.delete(f"/api/v1/cases/{case['id']}/jobs/{job['id']}", headers=CSRF).status_code == 204
    assert stack.delete(f"/api/v1/cases/{case['id']}/jobs/{job['id']}", headers=CSRF).status_code == 404
    assert stack.delete(f"/api/v1/cases/{case['id']}", headers=CSRF).status_code == 204
    assert stack.get(f"/api/v1/jobs/{job['id']}").status_code == 200       # deleting a case keeps its analyses


def test_deleting_a_job_removes_it_its_decisions_and_unshared_evidence_only(stack, tmp_path):
    a = stack.post("/api/v1/jobs", files={"file": ("a.png", PNG)}, headers=CSRF).json()["id"]
    wait_done(stack, a)
    b = stack.post("/api/v1/jobs", files={"file": ("b.png", PNG)}, headers=CSRF).json()["id"]    # same bytes: one shared file
    wait_done(stack, b)
    stack.post(f"/api/v1/jobs/{a}/decisions", headers=CSRF, json={"decision": "suspicious"})
    assert stack.delete(f"/api/v1/jobs/{a}", headers=CSRF).status_code == 204
    assert stack.get(f"/api/v1/jobs/{a}").status_code == 404
    assert stack.get(f"/api/v1/jobs/{b}/evidence").status_code == 200       # still used by the other job
    assert stack.delete(f"/api/v1/jobs/{b}", headers=CSRF).status_code == 204
    assert not any(p.is_file() and p.suffix == ".png" for p in tmp_path.rglob("*"))   # last user gone: file removed
    assert stack.delete(f"/api/v1/jobs/{b}", headers=CSRF).status_code == 404
    events = [row for row in stack.get("/api/v1/audit?limit=100").json() if row["action"] == "job.delete"]
    assert len(events) == 2 and events[0]["detail"]["evidence_file_removed"] is True


def test_another_user_cannot_delete_a_job(stack):
    job = submit(stack, "hello")
    other = second_user(stack)
    assert other.delete(f"/api/v1/jobs/{job['id']}", headers=CSRF).status_code == 404
    assert stack.get(f"/api/v1/jobs/{job['id']}").status_code == 200


def test_citizen_reports_round_trip(stack):
    from app.services import public_store
    public_store.reset_for_tests()
    public_store.ensure_schema()
    public = TestClient(app)    # a visitor: no cookie
    sent = public.post("/api/v1/public/report", json={"consent": True, "kind": "message", "risk_level": "high", "scam_type": "Fake KYC",
                                                       "details": "asked for OTP", "indicators": ["http://x.example/"], "contact": "9999900000", "amount_lost": "500"})
    assert sent.status_code == 201 and sent.json()["reference"].startswith("SK-")
    listed = stack.get("/api/v1/reports").json()
    assert [r["reference"] for r in listed] == [sent.json()["reference"]] and listed[0]["status"] == "new" and listed[0]["indicators"] == ["http://x.example/"]
    assert stack.patch(f"/api/v1/reports/{listed[0]['id']}", headers=CSRF, json={"status": "forwarded", "admin_note": "to cyber cell"}).status_code == 200
    assert stack.get("/api/v1/reports?status=forwarded").json()[0]["admin_note"] == "to cyber cell"
    assert stack.get("/api/v1/reports?status=new").json() == []
    ana = second_user(stack)
    assert ana.get("/api/v1/reports").status_code == 403
    assert public.get("/api/v1/reports").status_code == 401
    usage = stack.get("/api/v1/stats/public-usage").json()
    assert usage["reports_by_status"] == {"forwarded": 1}
