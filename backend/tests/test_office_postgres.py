"""Report tracking, office advisories, trends and CSV export against a real PostgreSQL (opt-in, throw-away database)."""
import os

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import public_store
from test_cases_postgres import second_user, stack  # noqa: F401  (stack is a fixture)
from test_e2e_postgres import CSRF, admin_client, db  # noqa: F401

pytestmark = pytest.mark.skipif(not os.environ.get("SFIC_TEST_DATABASE_URL"), reason="set SFIC_TEST_DATABASE_URL to run against PostgreSQL")

REPORT = {"consent": True, "kind": "message", "risk_level": "high", "scam_type": "Fake KYC", "channel": "SMS",
          "details": "asked for OTP", "indicators": ["http://x.example/"], "contact": "=cmd|' /C calc'!A0", "amount_lost": "500"}


@pytest.fixture
def visitor():
    public_store.reset_for_tests()
    public_store.ensure_schema()
    return TestClient(app)    # no cookie


def test_a_citizen_can_track_only_status_and_dates(stack, visitor):
    sent = visitor.post("/api/v1/public/report", json=REPORT).json()["reference"]
    first = visitor.get(f"/api/v1/public/report/{sent}")
    assert first.status_code == 200 and first.json()["status"] == "new"
    assert set(first.json()) == {"reference", "status", "received_at", "updated_at"}   # no note, contact or details
    report_id = stack.get("/api/v1/reports").json()[0]["id"]
    assert stack.patch(f"/api/v1/reports/{report_id}", headers=CSRF, json={"status": "forwarded", "admin_note": "internal only"}).status_code == 200
    again = visitor.get(f"/api/v1/public/report/{sent.lower()}")   # case-insensitive
    assert again.json()["status"] == "forwarded" and "internal only" not in again.text
    assert visitor.get("/api/v1/public/report/SK-00000000").status_code == 404
    assert visitor.get("/api/v1/public/report/not-a-reference").status_code == 404


def test_advisories_are_published_by_administrators_and_seen_by_everyone(stack, visitor):
    assert visitor.get("/api/v1/public/advisories").json() == []
    assert visitor.post("/api/v1/advisories", headers=CSRF, json={"title": "x", "body": "y"}).status_code == 401
    other = second_user(stack)
    assert other.post("/api/v1/advisories", headers=CSRF, json={"title": "Fake bills", "body": "Electricity bill scam in Bhuj"}).status_code == 403
    made = stack.post("/api/v1/advisories", headers=CSRF, json={
        "severity": "urgent", "title": "Fake electricity bills", "body": "Callers threaten disconnection and ask for UPI payment.",
        "hi": {"title": "फ़र्जी बिजली बिल", "body": "कॉल करने वाले बिजली कटने की धमकी देकर UPI भुगतान माँगते हैं।"},
        "gu": {"title": "", "body": "incomplete translation is dropped"}})
    assert made.status_code == 201
    shown = visitor.get("/api/v1/public/advisories").json()
    assert len(shown) == 1 and shown[0]["severity"] == "urgent" and "hi" in shown[0]["translations"] and "gu" not in shown[0]["translations"]
    assert "created_by" not in shown[0]
    assert stack.post("/api/v1/advisories", headers=CSRF, json={"severity": "bad", "title": "abc", "body": "long enough body"}).status_code == 422
    assert stack.patch(f"/api/v1/advisories/{made.json()['id']}", headers=CSRF, json={"active": False}).status_code == 200
    assert visitor.get("/api/v1/public/advisories").json() == []
    assert len(stack.get("/api/v1/advisories").json()) == 1          # still visible to the office
    assert stack.delete(f"/api/v1/advisories/{made.json()['id']}", headers=CSRF).status_code == 204
    assert stack.get("/api/v1/advisories").json() == []
    actions = [row["action"] for row in stack.get("/api/v1/audit?limit=100").json()]
    assert {"advisory.create", "advisory.update", "advisory.delete"} <= set(actions)


def test_trends_and_csv_export(stack, visitor):
    for scam, channel in (("Fake KYC", "SMS"), ("Fake KYC", "WhatsApp"), ("UPI Fraud", "SMS")):
        assert visitor.post("/api/v1/public/report", json={**REPORT, "scam_type": scam, "channel": channel}).status_code == 201
    report_id = stack.get("/api/v1/reports").json()[0]["id"]
    stack.patch(f"/api/v1/reports/{report_id}", headers=CSRF, json={"status": "reviewing"})
    trends = stack.get("/api/v1/stats/report-trends").json()
    assert trends["total"] == 3 and trends["by_scam_type"][0] == {"label": "Fake KYC", "count": 2}
    assert {c["label"]: c["count"] for c in trends["by_channel"]} == {"SMS": 2, "WhatsApp": 1}
    assert trends["by_status"] == {"new": 2, "reviewing": 1} and trends["updated_reports"] == 1
    assert trends["average_hours_to_first_update"] is not None and sum(w["count"] for w in trends["weekly"]) == 3
    exported = stack.get("/api/v1/reports/export.csv")
    assert exported.status_code == 200 and exported.headers["content-type"].startswith("text/csv")
    lines = exported.text.strip().splitlines()
    assert len(lines) == 4 and lines[0].startswith("reference,created_at,status")
    assert "'=cmd" in exported.text and ",=cmd" not in exported.text      # formula injection neutralised
    assert second_user(stack).get("/api/v1/reports/export.csv").status_code == 403
    assert visitor.get("/api/v1/stats/report-trends").status_code == 401
    assert any(row["action"] == "reports.export" for row in stack.get("/api/v1/audit?limit=100").json())


def test_reporter_type_is_stored_validated_and_counted(stack, visitor):
    assert visitor.post("/api/v1/public/report", json={**REPORT, "reporter_type": "student"}).status_code == 201
    assert visitor.post("/api/v1/public/report", json={**REPORT, "reporter_type": "government_employee"}).status_code == 201
    assert visitor.post("/api/v1/public/report", json=REPORT).status_code == 201                       # optional
    assert visitor.post("/api/v1/public/report", json={**REPORT, "reporter_type": "hacker"}).status_code == 422
    listed = stack.get("/api/v1/reports").json()
    assert sorted(r["reporter_type"] for r in listed) == ["", "government_employee", "student"]
    trends = stack.get("/api/v1/stats/report-trends").json()
    assert {x["label"]: x["count"] for x in trends["by_reporter_type"]} == {"student": 1, "government_employee": 1, "not_stated": 1}


def test_report_retention_deletes_only_old_reports(stack, visitor):
    from datetime import datetime, timedelta, timezone
    from app.core.database import connect
    for _ in range(2):
        assert visitor.post("/api/v1/public/report", json=REPORT).status_code == 201
    with connect() as connection:
        connection.execute("UPDATE citizen_reports SET created_at = now() - interval '400 days' WHERE id = (SELECT min(id) FROM citizen_reports)")
    assert public_store.purge_reports_older_than(365, datetime.now(timezone.utc)) == 1
    assert len(stack.get("/api/v1/reports").json()) == 1
    assert public_store.purge_reports_older_than(365, datetime.now(timezone.utc) + timedelta(days=1)) == 0
