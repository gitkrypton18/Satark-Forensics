"""Bulk ingest, case report, graph, copilot and tree against a real PostgreSQL (opt-in, throw-away database)."""
import os
import time

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import analysis_service, case_store, copilot_llm, copilot_service, graph_service, public_store
from test_cases_postgres import second_user, stack  # noqa: F401  (stack is a fixture)
from test_e2e_postgres import CSRF, admin_client, db, wait_done  # noqa: F401

pytestmark = pytest.mark.skipif(not os.environ.get("SFIC_TEST_DATABASE_URL"), reason="set SFIC_TEST_DATABASE_URL to run against PostgreSQL")

CSV = (b"id,message\n"
       b"1,Your KYC is expired update at http://kyc-update.example/login now\n"
       b"2,Reminder: finish KYC at http://kyc-update.example/login today\n"
       b"3,Lunch tomorrow?\n"
       b"4,\n")


@pytest.fixture
def world(stack, monkeypatch):
    case_store.reset_for_tests()
    public_store.reset_for_tests()
    graph_service.clear_cache()
    copilot_service.clear_memory("e2e-owner")

    def run(request):
        text = request.get("text", "")
        urls = [w for w in text.split() if w.startswith("http")]
        bad = bool(urls)
        return {"kind": request["kind"], "warnings": [], "observed_indicators": [{"type": "url", "value": u, "normalized": u} for u in urls],
                "components": {"intent": {"predictions": [{"label": "Fake KYC" if bad else "Legitimate / Benign", "scores": {}}]}},
                "risk_assessment": {"risk_level": "high" if bad else "insufficient_evidence", "reasons": ["Message classifier predicts scam"] if bad else ["No signals"], "limitations": []},
                "verdict": "unknown_insufficient_evidence"}

    monkeypatch.setattr(analysis_service, "run", run)
    return stack


def ingest(client, data=CSV, name="sms.csv"):
    r = client.post("/api/v1/ingest/bulk", files={"file": (name, data)}, data={"title": "Test wave"}, headers=CSRF)
    assert r.status_code == 202, r.text
    out = r.json()
    for job_id in out["job_ids"]:
        wait_done(client, job_id)
    return out


def test_bulk_ingest_creates_a_case_with_one_job_per_row(world):
    out = ingest(world)
    assert out["accepted"] == 3 and out["skipped_count"] == 1 and out["skipped"][0]["reason"] == "empty text"
    case = world.get(f"/api/v1/cases/{out['case_id']}").json()
    assert case["title"] == "Test wave" and len(case["jobs"]) == 3 and {j["risk_level"] for j in case["jobs"]} == {"high", "insufficient_evidence"}
    assert "ingest.bulk" in {a["action"] for a in world.get("/api/v1/audit?limit=50").json()}


def test_bulk_ingest_validation_and_ownership(world):
    assert world.post("/api/v1/ingest/bulk", files={"file": ("a.csv", b"foo,bar\n1,2\n")}, headers=CSRF).status_code == 422
    assert world.post("/api/v1/ingest/bulk", files={"file": ("a.csv", b"x" * 2_000_100)}, headers=CSRF).status_code == 413
    assert world.post("/api/v1/ingest/bulk", headers=CSRF, data={"x": "y"}).status_code == 422
    out = ingest(world)
    other = second_user(world)
    assert other.get(f"/api/v1/cases/{out['case_id']}").status_code == 404
    assert other.get(f"/api/v1/cases/{out['case_id']}/report.pdf").status_code == 404
    assert TestClient(app).post("/api/v1/ingest/bulk", files={"file": ("a.csv", CSV)}).status_code == 401


def test_case_report_is_a_real_pdf_with_limitations(world):
    out = ingest(world)
    r = world.get(f"/api/v1/cases/{out['case_id']}/report.pdf")
    assert r.status_code == 200 and r.content[:5] == b"%PDF-" and r.headers["content-type"] == "application/pdf" and len(r.content) > 1500
    assert "no-store" in r.headers["cache-control"]


def test_graph_overview_ego_and_campaigns(world):
    ingest(world)
    ov = world.get("/api/v1/graph/overview").json()
    assert ov["summary"]["indicators_reused"] == 1 and ov["hubs"][0]["label"] == "http://kyc-update.example/login" and ov["hubs"][0]["analyses"] == 2
    assert len(ov["campaigns"]) == 1 and ov["campaigns"][0]["status"] == "proposed" and ov["campaigns"][0]["size"] == 2
    assert ov["graph"]["nodes"] and "reuse" in ov["meaning"]
    ego = world.get("/api/v1/graph/ego", params={"entity": "kyc-update", "depth": 2}).json()
    assert ego["found"] and {n["kind"] for n in ego["nodes"]} >= {"url", "job"}
    assert world.get("/api/v1/graph/ego", params={"entity": "nothing-here"}).json()["found"] is False
    assert world.get("/api/v1/graph/ego").status_code == 422
    assert world.get("/api/v1/graph/overview?scope=all").status_code == 200


def test_graph_scope_is_owner_only_unless_admin(world):
    ingest(world)
    other = second_user(world)
    assert other.get("/api/v1/graph/overview").json()["summary"]["nodes"] == 0       # cannot see the admin's analyses
    assert other.get("/api/v1/graph/overview?scope=all").status_code == 403
    assert other.post("/api/v1/graph/tree", json={"entity": "kyc-update"}, headers=CSRF).json()["found"] is False


def test_copilot_answers_from_the_data_with_citations(world):
    out = ingest(world)
    q = lambda text, lang="en": world.post("/api/v1/copilot/query", json={"question": text, "language": lang}, headers=CSRF)
    summary = q("give me a summary").json()
    assert summary["mode"] == "rules" and "3 analyses" in summary["answer"] and "2 high risk" in summary["answer"] and "not proof of safety" in summary["answer"]
    assert "3" in q("सारांश", "hi").json()["answer"] and "વિશ્લેષણ" in q("સારાંશ", "gu").json()["answer"]
    recent = q("show recent high risk items").json()
    assert len(recent["citations"]) == 2 and all(c["type"] == "job" for c in recent["citations"])
    assert "Fake KYC (2)" in q("what scam types do I have").json()["answer"]
    linked = q("are any analyses linked").json()
    assert "1 possible linked group" in linked["answer"] and "not established campaigns" in linked["answer"]
    link = q("what do you know about http://kyc-update.example/login").json()
    assert "2 analysis" in link["answer"] and len(link["citations"]) == 2 and link["tree_entity"].startswith("url:")
    first = q(f"explain {out['job_ids'][0]}").json()
    assert "1 other analyses share" in first["answer"] or "1 other analysis" in first["answer"]
    job_id = out["job_ids"][0]
    job = q(f"explain {job_id}").json()
    assert "high risk" in job["answer"] and job["citations"][0]["id"] == job_id
    missing = q("who is 9123456789").json()
    assert missing["unknown"] == ["9123456789"] and "could not find" in missing["answer"]
    assert "safe" not in " ".join(summary["answer"].split()).replace("not proof of safety", "")
    assert world.post("/api/v1/copilot/query", json={"question": "x" * 600}, headers=CSRF).status_code == 422
    assert world.post("/api/v1/copilot/query", json={"question": "hi", "language": "fr"}, headers=CSRF).status_code == 422


def test_copilot_is_scoped_and_remembers_follow_ups(world):
    ingest(world)
    other = second_user(world)
    assert "no analyses" in other.post("/api/v1/copilot/query", json={"question": "give me a summary"}, headers=CSRF).json()["answer"].lower()
    world.post("/api/v1/copilot/query", json={"question": "tell me about http://kyc-update.example/login"}, headers=CSRF)
    follow = world.post("/api/v1/copilot/query", json={"question": "what else shares it"}, headers=CSRF).json()
    assert follow["intent"] == "entity"                       # "it" resolved from the previous turn
    assert world.delete("/api/v1/copilot/memory", headers=CSRF).status_code == 204


def test_citizen_reports_appear_in_the_district_graph_for_admins_only(world):
    ingest(world)
    TestClient(app).post("/api/v1/public/report", json={"consent": True, "kind": "message", "risk_level": "high", "scam_type": "Fake KYC",
                                                        "indicators": ["http://kyc-update.example/login"]})
    graph_service.clear_cache()
    district = world.get("/api/v1/graph/overview?scope=all").json()
    assert district["hubs"][0]["analyses"] == 3 and district["summary"]["by_kind"].get("report") == 1
    assert world.get("/api/v1/graph/overview").json()["hubs"][0]["analyses"] == 2          # personal scope excludes reports
    admin_q = world.post("/api/v1/copilot/query", json={"question": "citizen reports by status"}, headers=CSRF).json()
    assert "new (1)" in admin_q["answer"]
    ana = second_user(world)
    assert "administrators only" in ana.post("/api/v1/copilot/query", json={"question": "citizen reports by status"}, headers=CSRF).json()["answer"].lower()


def test_tree_has_deterministic_labels_and_an_llm_can_annotate_it(world, monkeypatch):
    ingest(world)
    tree = world.post("/api/v1/graph/tree", json={"entity": "kyc-update", "depth": 2}, headers=CSRF).json()
    assert tree["found"] and tree["annotated"] is False and "reuse only" in tree["narrative"]
    assert all(n["role"] and n["suspicion"] for n in tree["nodes"])
    root = next(n for n in tree["nodes"] if n["kind"] == "url")
    assert root["role"] == "Link" and "2 analyses" in root["suspicion"]
    monkeypatch.setenv("COPILOT_LLM_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY_1", "test-key")
    import httpx
    reply = {"annotations": {root["id"]: {"role": "Reused phishing link", "suspicion": "Appears in 2 analyses."}, "bogus-id": {"role": "x", "suspicion": "y"}},
             "narrative": "A link seen in 2 analyses connects the items."}
    import json
    monkeypatch.setattr(copilot_llm, "_post", lambda *a: httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(reply)}]}}]}))
    copilot_llm.reset_for_tests()
    annotated = world.post("/api/v1/graph/tree", json={"entity": "kyc-update", "depth": 2}, headers=CSRF).json()
    node = next(n for n in annotated["nodes"] if n["id"] == root["id"])
    assert annotated["annotated"] and node["role"] == "Reused phishing link" and annotated["narrative"].startswith("A link seen")
    assert all(n["id"] != "bogus-id" for n in annotated["nodes"])
    reply["narrative"] = "This link is completely safe and used by 77 people."
    bad = world.post("/api/v1/graph/tree", json={"entity": "kyc-update", "depth": 2}, headers=CSRF).json()
    assert "completely safe" not in bad["narrative"]
    assert world.get("/api/v1/copilot/status").json()["llm_enabled"] is True


def test_public_help_endpoint_needs_no_sign_in(world):
    pub = TestClient(app)
    got = pub.post("/api/v1/public/help", json={"question": "I shared my OTP", "language": "en"})
    assert got.status_code == 200 and got.json()["matched"] and "1930" in got.json()["answer"]
    assert pub.post("/api/v1/public/help", json={"question": "x", "language": "xx"}).status_code == 422
    assert len(pub.get("/api/v1/public/help/suggestions?language=hi").json()) == 6
