from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.deps import current_user
from app.core.config import settings
from app.main import app
from app.services import ml_service, public_store

client = TestClient(app)
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
SCAM = {"schema_version": "1.0", "kind": "message", "review_required": True, "warnings": [],
        "components": {"message": {"predictions": [{"label": "scam", "scores": {"scam": 0.9}}]},
                       "intent": {"predictions": [{"label": "Fake KYC", "scores": {"Fake KYC": 0.8}}]}},
        "observed_indicators": [{"type": "url", "value": "http://x.example/", "normalized": "http://x.example/"}]}


@pytest.fixture
def seen(monkeypatch):
    calls, counted = [], []

    def fake(request):
        calls.append(dict(request))
        if "path" in request:
            assert Path(request["path"]).is_file()
        return {**SCAM, "kind": request["kind"]}

    monkeypatch.setattr(ml_service, "run_analysis", fake)
    monkeypatch.setattr(public_store, "record", lambda *a, **k: counted.append((a, k)))
    return calls, counted


def test_check_needs_no_sign_in_and_returns_a_plain_view(seen):
    app.dependency_overrides.pop(current_user, None)   # a visitor has no session
    calls, counted = seen
    response = client.post("/api/v1/public/check", json={"kind": "message", "text": "Update KYC http://x.example/"})
    assert response.status_code == 200
    body = response.json()
    assert body["level"] == "medium" and body["scam_type"] == "Fake KYC" and body["stored"] is False
    assert body["indicators"] == [{"type": "url", "value": "http://x.example/"}]
    assert "verdict" not in body and "safe" not in str(body["level"])
    assert calls == [{"kind": "message", "text": "Update KYC http://x.example/"}]   # nothing but kind and text reaches the analysis
    assert counted[0][0][:2] == ("check", "message")


def test_check_never_asks_for_live_link_checks_or_other_options(seen):
    app.dependency_overrides.pop(current_user, None)
    for extra in ({"network_checks": True}, {"path": "C:/x"}, {"url_checks_enabled": True}):
        assert client.post("/api/v1/public/check", json={"kind": "url", "text": "http://a.example/", **extra}).status_code == 422


def test_file_check_uses_a_temp_file_and_stores_nothing(seen, tmp_path, monkeypatch):
    app.dependency_overrides.pop(current_user, None)
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    calls, _ = seen
    response = client.post("/api/v1/public/check", files={"file": ("shot.png", PNG)})
    assert response.status_code == 200 and calls[0]["kind"] == "image"
    assert not Path(calls[0]["path"]).exists() and list(tmp_path.iterdir()) == []


def test_bad_uploads_and_the_off_switch(seen, monkeypatch):
    app.dependency_overrides.pop(current_user, None)
    assert client.post("/api/v1/public/check", files={"file": ("a.joblib", b"x")}).status_code == 415
    monkeypatch.setattr(settings, "public_check_enabled", False)
    assert client.post("/api/v1/public/check", json={"kind": "message", "text": "x"}).status_code == 404
    assert client.post("/api/v1/public/event", json={"event": "report_opened"}).status_code == 404


def test_events_accept_only_known_categories(seen):
    app.dependency_overrides.pop(current_user, None)
    _, counted = seen
    assert client.post("/api/v1/public/event", json={"event": "report_opened", "kind": "message", "risk_level": "high"}).status_code == 204
    assert client.post("/api/v1/public/event", json={"event": "check"}).status_code == 422
    assert client.post("/api/v1/public/event", json={"event": "report_copied", "text": "secret"}).status_code == 422
    assert [c[0][0] for c in counted] == ["report_opened"]


def test_usage_totals_are_admin_only(monkeypatch):
    monkeypatch.setattr(public_store, "ensure_schema", lambda: None)
    monkeypatch.setattr(public_store, "summary", lambda days: {"days": days, "checks": 3})
    assert client.get("/api/v1/stats/public-usage?days=7").json() == {"days": 7, "checks": 3}
    app.dependency_overrides[current_user] = lambda: {"username": "ana", "role": "analyst", "token_version": 0, "disabled": False}
    assert client.get("/api/v1/stats/public-usage").status_code == 403
    app.dependency_overrides.pop(current_user, None)
    assert client.get("/api/v1/stats/public-usage").status_code == 401


def test_record_drops_unknown_values_and_never_raises(monkeypatch):
    sent = []

    class Conn:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def execute(self, sql, args): sent.append(args)

    monkeypatch.setattr(public_store, "ensure_schema", lambda: None)
    monkeypatch.setattr(public_store, "connect", lambda: Conn())
    public_store.record("check", "message<script>", "very-high", "Fake KYC")
    public_store.record("not-an-event", "message")
    assert sent == [("check", None, None, "Fake KYC")]   # unknown kind and level dropped, unknown event not stored
    monkeypatch.setattr(public_store, "connect", lambda: (_ for _ in ()).throw(RuntimeError("db down")))
    public_store.record("check", "message", "high", None)   # must not raise


# --- citizen reports ----------------------------------------------------------------------------

REPORT = {"consent": True, "kind": "message", "risk_level": "high", "scam_type": "Fake KYC", "incident_when": "today 10am",
          "channel": "SMS", "amount_lost": "5000", "details": "They asked for my OTP", "indicators": ["http://x.example/"], "contact": "9999900000"}


def test_a_report_needs_explicit_consent_and_accepts_no_unknown_fields(monkeypatch):
    app.dependency_overrides.pop(current_user, None)
    saved = []
    monkeypatch.setattr(public_store, "create_report", lambda data: saved.append(data) or "SK-TEST0001")
    monkeypatch.setattr(public_store, "record", lambda *a, **k: None)
    assert client.post("/api/v1/public/report", json={**REPORT, "consent": False}).status_code == 422
    assert client.post("/api/v1/public/report", json={k: v for k, v in REPORT.items() if k != "consent"}).status_code == 422
    assert client.post("/api/v1/public/report", json={**REPORT, "ip": "1.2.3.4"}).status_code == 422
    assert client.post("/api/v1/public/report", json={**REPORT, "details": "x" * 4001}).status_code == 422
    assert client.post("/api/v1/public/report", json={**REPORT, "indicators": ["a"] * 21}).status_code == 422
    assert saved == []
    ok = client.post("/api/v1/public/report", json=REPORT)
    assert ok.status_code == 201 and ok.json()["reference"] == "SK-TEST0001" and "not a police complaint" in ok.json()["notice"]
    assert saved[0]["details"] == "They asked for my OTP" and "consent" not in saved[0]


def test_a_failed_save_is_reported_to_the_visitor(monkeypatch):
    app.dependency_overrides.pop(current_user, None)
    monkeypatch.setattr(public_store, "create_report", lambda data: (_ for _ in ()).throw(RuntimeError("db down")))
    assert client.post("/api/v1/public/report", json=REPORT).status_code == 503


def test_reports_are_listed_and_updated_by_administrators_only(monkeypatch, audit_events):
    monkeypatch.setattr(public_store, "ensure_schema", lambda: None)
    monkeypatch.setattr(public_store, "list_reports", lambda status=None: [{"id": 1, "reference": "SK-1", "status": status or "new"}])
    changes = []
    monkeypatch.setattr(public_store, "update_report", lambda i, s, n: changes.append((i, s, n)) or i == 1)
    assert client.get("/api/v1/reports?status=closed").json()[0]["status"] == "closed"
    assert client.patch("/api/v1/reports/1", json={"status": "forwarded", "admin_note": "sent to SP"}).status_code == 200
    assert changes == [(1, "forwarded", "sent to SP")] and any(e[1] == "report.update" for e in audit_events)
    assert client.patch("/api/v1/reports/2", json={"status": "closed"}).status_code == 404
    assert client.patch("/api/v1/reports/1", json={"status": "bogus"}).status_code == 422
    app.dependency_overrides[current_user] = lambda: {"username": "ana", "role": "analyst", "token_version": 0, "disabled": False}
    assert client.get("/api/v1/reports").status_code == 403
    assert client.patch("/api/v1/reports/1", json={"status": "closed"}).status_code == 403
    app.dependency_overrides.pop(current_user, None)
    assert client.get("/api/v1/reports").status_code == 401


def test_batch_check_returns_one_result_per_item_and_is_bounded(seen):
    app.dependency_overrides.pop(current_user, None)
    calls, counted = seen
    items = [{"kind": "message", "text": "Update KYC http://x.example/"}, {"kind": "url", "text": "http://x.example/a"}]
    response = client.post("/api/v1/public/check-batch", json={"items": items})
    assert response.status_code == 200
    results = response.json()["results"]
    assert len(results) == 2 and all(r["level"] == "medium" and "indicators" not in r for r in results)
    assert len(counted) == 1                                    # counted once, not per item
    assert client.post("/api/v1/public/check-batch", json={"items": items * 13}).status_code == 422
    assert client.post("/api/v1/public/check-batch", json={"items": [{"kind": "email", "text": "x"}]}).status_code == 422
    assert client.post("/api/v1/public/check-batch", json={"items": [{"kind": "message", "text": "x" * 2001}]}).status_code == 422


def test_lookup_endpoint_validates_and_never_echoes_the_number(seen):
    app.dependency_overrides.pop(current_user, None)
    response = client.post("/api/v1/public/lookup", json={"kind": "phone", "value": "9812345678", "claim": "bank"})
    assert response.status_code == 200 and response.json()["level"] == "medium"
    assert "98123" not in response.text
    assert client.post("/api/v1/public/lookup", json={"kind": "email", "value": "a@b.c"}).status_code == 422
    assert client.post("/api/v1/public/lookup", json={"kind": "phone", "value": "9", "extra": 1}).status_code == 422


def test_feedback_events_are_accepted_and_free_text_is_not(seen):
    app.dependency_overrides.pop(current_user, None)
    ok = client.post("/api/v1/public/event", json={"event": "feedback_false_alarm", "kind": "url", "risk_level": "high"})
    assert ok.status_code == 204
    assert client.post("/api/v1/public/event", json={"event": "feedback_missed", "text": "secret"}).status_code == 422
