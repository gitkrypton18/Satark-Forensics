import time

import pytest
from fastapi.testclient import TestClient

from app.api.deps import current_user
from app.core.config import settings
from app.main import app
from app.services import analysis_service, ml_service, public_store, text_normalizer
from app.services.risk_fusion import fuse
from app.services.url_insights import analyse

client = TestClient(app)


def codes(url):
    return {c for c, _, _ in analyse(url)["signals"]}


# ---- de-obfuscation ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("raw,expected", [
    ("Visit hxxps://sbi-kyc-update[.]xyz/login now", "Visit https://sbi-kyc-update.xyz/login now"),
    ("go to hxxp://evil(.)top/a", "go to http://evil.top/a"),
    ("mail support(at)bank(dot)com", "mail support@bank.com"),
    ("pay​t​m http ://bit.ly/x", "paytm http://bit.ly/x"),
    ("ｈｔｔｐ://ｅｘａｍｐｌｅ.com", "http://example.com"),
    ("plain text with no link", "plain text with no link"),
])
def test_normaliser_undoes_common_tricks(raw, expected):
    assert text_normalizer.normalise(raw)[0] == expected


def test_normaliser_flags_only_real_changes():
    assert text_normalizer.normalise("hello https://irctc.co.in/x")[1] == []
    assert "hidden_characters" in text_normalizer.normalise("a​b")[1]
    assert "defanged_link" in text_normalizer.normalise("hxxp://a[.]b")[1]


def test_obfuscated_scam_link_is_analysed_after_cleanup(monkeypatch):
    seen = {}

    def fake(request):
        seen.update(request)
        return {"kind": request["kind"], "components": {}, "warnings": [], "observed_indicators":
                [{"type": "url", "normalized": "http://sbi-kyc-update.xyz/login"}]}

    monkeypatch.setattr(ml_service, "run_analysis", fake)
    result = analysis_service.run({"kind": "message", "text": "Update at hxxp://sbi-kyc-update[.]xyz/login"})
    assert seen["text"] == "Update at http://sbi-kyc-update.xyz/login"
    assert result["normalisation"] == ["defanged_link"]
    assert any(s["code"] == "input_obfuscated_link" for s in result["risk_assessment"]["signals"])
    assert result["risk_assessment"]["risk_level"] in ("medium", "high")   # brand imitation still found
    assert result["risk_assessment"]["engine_version"] == "risk_fusion_v3"


# ---- look-alike domains --------------------------------------------------------------------------------------------
def test_cyrillic_lookalike_of_a_brand_is_caught():
    url = "https://pаytm-kyc.com/login"      # Cyrillic a
    assert {"url_mixed_script", "url_brand_lookalike"} <= codes(url)


def test_punycode_form_is_decoded_before_judging():
    puny = "pаytm-kyc.com".encode("idna").decode("ascii")
    assert puny.startswith("xn--")
    assert "url_mixed_script" in codes(f"https://{puny}/")


def test_digits_for_letters_and_typos_are_caught():
    assert "url_brand_lookalike" in codes("https://g00gle-support.net/")
    assert "url_brand_lookalike" in codes("https://amaz0n-refund.in/")
    assert "url_brand_lookalike" in codes("https://paytrn.in/")


def test_legitimate_indian_script_domain_and_real_brands_are_not_flagged():
    assert "url_mixed_script" not in codes("https://भारत.example/")
    assert "url_brand_lookalike" not in codes("https://www.google.com/")
    assert "url_brand_lookalike" not in codes("https://www.amazon.in/dp/1")
    assert "url_brand_lookalike" not in codes("https://hdfc.bank.in/")


def test_every_result_carries_score_main_reason_first_and_next_action():
    signals_result = {"kind": "message", "components": {"message": {"predictions": [{"label": "scam", "scores": {"scam": 0.9}}]}},
                      "rule_signals": [{"code": "rule_secret_request", "text": "Asks you to share an OTP", "matched": "share otp"}],
                      "observed_indicators": [{"type": "url", "normalized": "http://sbi-kyc-update.xyz/x"}], "warnings": []}
    out = fuse(signals_result)
    assert out["risk_level"] == "high" and 80 <= out["score"] <= 100
    assert out["reasons"][0] in {s["text"] for s in out["signals"] if s["strength"] == "moderate"}
    assert "1930" in out["recommended_action"]
    quiet = fuse({"kind": "message", "components": {}, "warnings": []})
    assert quiet["risk_level"] == "insufficient_evidence" and quiet["score"] < 20
    assert "guarantee" in quiet["recommended_action"]


# ---- API behaviour -------------------------------------------------------------------------------------------------
@pytest.fixture
def fake_engine(monkeypatch):
    calls = []

    def fake(request):
        calls.append(dict(request))
        return {"kind": request["kind"], "components": {}, "warnings": [], "observed_indicators": []}

    monkeypatch.setattr(ml_service, "run_analysis", fake)
    monkeypatch.setattr(public_store, "record", lambda *a, **k: None)
    app.dependency_overrides.pop(current_user, None)
    return calls


def test_request_id_timing_and_security_headers_on_every_response(fake_engine):
    r = client.post("/api/v1/public/check", json={"kind": "message", "text": "hello there friend"}, headers={"X-Request-ID": "abc-12345678"})
    assert r.headers["x-request-id"] == "abc-12345678"
    assert r.headers["server-timing"].startswith("app;dur=")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["cache-control"] == "no-store"
    bad = client.post("/api/v1/public/check", json={"kind": "message", "text": "x"}, headers={"X-Request-ID": "bad id with spaces"})
    assert bad.headers["x-request-id"] != "bad id with spaces"          # unsafe ids are replaced, never echoed


def test_repeat_text_is_served_from_the_cache_without_reanalysis(fake_engine):
    body = {"kind": "message", "text": "Update your KYC today or the account closes"}
    first = client.post("/api/v1/public/check", json=body).json()
    second = client.post("/api/v1/public/check", json=body).json()
    assert first == second and len(fake_engine) == 1
    assert client.post("/api/v1/public/check", json={**body, "text": body["text"] + "!"}).status_code == 200
    assert len(fake_engine) == 2


def test_expired_cache_entries_are_actually_freed(monkeypatch):
    from app.services import result_cache
    monkeypatch.setattr(settings, "result_cache_max", 10)
    monkeypatch.setattr(settings, "result_cache_ttl_seconds", 0)
    result_cache.put("a", {"x": 1})
    result_cache.put("b", {"x": 2})
    assert result_cache.stats()["entries"] == 2          # hidden by expiry but still in memory
    assert result_cache.sweep() == 2
    assert result_cache.stats()["entries"] == 0


def test_cache_can_be_disabled(fake_engine, monkeypatch):
    monkeypatch.setattr(settings, "result_cache_max", 0)
    body = {"kind": "message", "text": "same text again and again"}
    client.post("/api/v1/public/check", json=body)
    client.post("/api/v1/public/check", json=body)
    assert len(fake_engine) == 2


def test_a_slow_analysis_times_out_with_a_clear_error(monkeypatch, fake_engine):
    monkeypatch.setattr(settings, "analysis_timeout_seconds", 0.2)
    monkeypatch.setattr(ml_service, "run_analysis", lambda request: (time.sleep(1.0), {"kind": "message", "components": {}, "warnings": []})[1])
    r = client.post("/api/v1/public/check", json={"kind": "message", "text": "this will be slow"})
    assert r.status_code == 504 and "too long" in r.json()["detail"]


def test_malformed_and_hostile_input_never_crashes(fake_engine):
    for body in ({"kind": "message", "text": ""}, {"kind": "nope", "text": "x"}, {"text": "x"}, {"kind": "url"}, [], "str"):
        assert client.post("/api/v1/public/check", json=body).status_code == 422
    assert client.post("/api/v1/public/check", content=b"\xff\xfe not json", headers={"Content-Type": "application/json"}).status_code == 422
    assert client.post("/api/v1/public/check", json={"kind": "message", "text": "x" * (settings.max_text_chars + 1)}).status_code == 413
    emoji = client.post("/api/v1/public/check", json={"kind": "message", "text": "🚨🚨 ક્લિક કરો http://bit.ly/x ‮"})
    assert emoji.status_code == 200


def test_metrics_endpoint_is_admin_only_and_reports_latency(fake_engine):
    client.post("/api/v1/public/check", json={"kind": "message", "text": "metrics warm up text"})
    app.dependency_overrides[current_user] = lambda: {"username": "a", "role": "analyst", "token_version": 0, "disabled": False}
    assert client.get("/api/v1/health/metrics").status_code == 403
    app.dependency_overrides[current_user] = lambda: {"username": "a", "role": "admin", "token_version": 0, "disabled": False}
    body = client.get("/api/v1/health/metrics").json()
    assert "public/check" in body["routes"] and body["routes"]["public/check"]["p95_ms"] >= 0
    assert "hits" in body["result_cache"]


def _intent_result(url, intent="Courier Scam", message_label="scam"):
    return {"kind": "message", "warnings": [], "observed_indicators": [{"type": "url", "normalized": url}],
            "components": {"message": {"predictions": [{"label": message_label, "scores": {message_label: 0.9}}]},
                           "intent": {"predictions": [{"label": intent, "scores": {intent: 0.8}}]}}}


def test_model_only_alert_on_a_message_with_only_an_official_link_is_weak():
    assert fuse(_intent_result("https://www.amazon.in/gp/your-account/order-details"))["risk_level"] == "low"
    # the same wording pointing at an unknown site is still a warning
    assert fuse(_intent_result("https://amaz0n-parcel.top/track"))["risk_level"] in ("medium", "high")
    # and a rule hit keeps it strong even with an official link in the text
    rule = {"code": "rule_secret_request", "text": "Asks you to share an OTP", "matched": "share otp"}
    assert fuse({**_intent_result("https://www.amazon.in/x"), "rule_signals": [rule]})["risk_level"] == "high"
