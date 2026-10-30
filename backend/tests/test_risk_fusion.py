import json

import pytest

from app.services.risk_fusion import fuse


def comp(label, score=0.9):
    return {"predictions": [{"label": label, "scores": {label: score}}]}


def message(label="benign", intent="Legitimate / Benign", social=(), urls=None, **extra):
    components = {"message": comp(label), "intent": comp(intent),
                  "social_engineering": {n: comp("1" if n in social else "0") for n in
                                         ("urgency", "fear", "authority_impersonation",
                                          "reward_bait", "financial_pressure")}}
    if urls is not None:
        components["urls"] = {"count": len(urls), "predictions": [{"label": u, "scores": {u: 0.9}} for u in urls]}
    return {"kind": "message", "components": components, "warnings": [], **extra}


def test_benign_prediction_is_never_safe():
    out = fuse(message())
    assert out["risk_level"] == "insufficient_evidence"
    assert out["assessment_status"] == "research_assessment_review_required"
    assert out["calibrated"] is False
    blob = json.dumps(out).lower()
    assert '"risk_level": "safe"' not in blob and "benign verdict" not in blob
    assert "not evidence of safety" in out["reasons"][0]


def test_text_heads_agreeing_do_not_corroborate_each_other():
    # Message model + intent head read the same text: a benign OTP false positive stays medium.
    assert fuse(message("scam", "OTP / Credential Theft", social=("urgency",)))["risk_level"] == "medium"


def test_corroborated_scam_is_high_with_reasons():
    out = fuse(message("scam", "OTP / Credential Theft", social=("urgency",), urls=["phishing"]))
    assert out["risk_level"] == "high"
    assert "Urgency language detected" in out["reasons"]
    assert "URL has phishing-like lexical patterns" in out["reasons"]
    assert any("false positives" in text for text in out["limitations"])


def test_single_model_signal_is_medium():
    assert fuse(message("scam"))["risk_level"] == "medium"


def test_weak_signals_only_are_low():
    assert fuse(message(social=("urgency", "fear")))["risk_level"] == "low"


def test_feed_listing_is_high_and_missing_listing_is_not_safety():
    listed = message(reputation={"results": [{"url": "http://x", "status": "listed_in_snapshot"}]})
    assert fuse(listed)["risk_level"] == "high"
    unlisted = message(reputation={"results": [{"url": "http://x", "status": "not_listed_in_snapshot"}]})
    assert fuse(unlisted)["risk_level"] == "insufficient_evidence"


def test_media_and_language_limitations():
    out = fuse(message(media={"method": "local_tesseract", "truncated_text": True},
                       warnings=["Language is uncertain or outside validated English/Hindi coverage; x"]))
    text = " ".join(out["limitations"])
    assert "local_tesseract" in text and "truncated" in text and "Language is uncertain" in text


def test_email_and_transcript_kinds():
    email = fuse({"kind": "email", "components": {"email": comp("unwanted")}, "warnings": []})
    assert email["risk_level"] == "medium" or email["risk_level"] == "low"
    assert any("SPF/DKIM/DMARC" in text for text in email["limitations"])
    call = fuse({"kind": "transcript", "components": {"transcript": comp("scam")}, "warnings": []})
    assert call["risk_level"] == "medium"


@pytest.mark.parametrize("result", [{}, {"kind": "url"}, {"kind": "message", "components": {}}])
def test_sparse_results_do_not_crash(result):
    assert fuse(result)["risk_level"] == "insufficient_evidence"
