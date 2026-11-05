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


def transcript(language, label="scam"):
    return {"kind": "transcript", "components": {"transcript": comp(label)}, "warnings": [],
            "language_identification": {"predictions": [{"status": "detected", "language": language}]}}


def test_transcript_model_ignored_outside_english():
    out = fuse(transcript("gu"))
    assert out["risk_level"] == "insufficient_evidence"
    assert not any("Transcript classifier" in reason for reason in out["reasons"])
    assert any("transcript model was not used" in text for text in out["limitations"])


def test_transcript_model_still_used_in_english():
    assert fuse(transcript("en"))["risk_level"] == "medium"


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


# --- QR, email header, network and URL-structure signals ----------------------------------------

def codes(out):
    return {s["code"] for s in out["signals"]}


def test_a_upi_qr_payment_request_is_a_weak_signal_only():
    out = fuse({"kind": "message", "components": {}, "observed_indicators": [{"type": "qr_upi_payment", "value": "x@ybl"}]})
    assert out["risk_level"] == "low" and "qr_upi_payment_request" in codes(out)


def test_text_models_are_ignored_when_the_only_text_is_a_qr_payload():
    result = message("scam", "OTP / Credential Theft", social=("urgency",), urls=["phishing"], media={"text_source": "qr_only"})
    out = fuse(result)
    assert codes(out) == {"url_model_phishing"} and out["risk_level"] == "medium"
    assert any("QR code" in text for text in out["limitations"])
    both = fuse(message("scam", media={"text_source": "ocr+qr"}))
    assert "message_model_positive" in codes(both)


def headers(*flag_codes):
    return {"kind": "email", "components": {}, "media": {"headers": {"flags": [{"code": c, "detail": c} for c in flag_codes]}}}


def test_header_findings_are_graded_and_a_display_name_trick_is_moderate():
    assert fuse(headers("reply_to_differs", "spf_fail_claimed"))["risk_level"] == "low"
    assert fuse(headers("display_name_address_mismatch"))["risk_level"] == "medium"
    assert fuse(headers("no_dkim_signature"))["risk_level"] == "insufficient_evidence"   # missing DKIM alone says nothing
    assert any("claims inside the message" in text for text in fuse(headers())["limitations"])


def test_header_trick_plus_a_phishing_url_is_corroborated_across_families():
    result = headers("display_name_address_mismatch")
    result["components"] = {"urls": {"count": 1, "predictions": [{"label": "phishing", "scores": {"phishing": 0.9}}]}}
    assert fuse(result)["risk_level"] == "high"


def test_network_findings_and_the_limitation_wording_follow_what_was_actually_checked():
    checked = {"kind": "url", "components": {}, "network_checks": {"status": "ok", "results": [
        {"status": "ok", "url": "http://a.example/", "flags": ["certificate_invalid", "redirects_to_a_different_domain"]}]}}
    out = fuse(checked)
    assert out["risk_level"] == "medium" and "network_certificate_invalid" in codes(out)
    assert not any("were not inspected" in text for text in out["limitations"])
    assert any("header-only network check" in text for text in out["limitations"])
    blocked = fuse({"kind": "url", "components": {}, "network_checks": {"status": "ok", "results": [{"status": "blocked", "flags": ["certificate_invalid"]}]}})
    assert blocked["risk_level"] == "insufficient_evidence"
    assert any("were not inspected" in text for text in blocked["limitations"])


def test_url_structure_signals_are_weak_and_deduplicated():
    urls = [{"type": "url", "normalized": u} for u in ("http://192.168.0.9/login", "http://10.1.1.1/x", "http://xn--e1afmkfd.example/", "http://u:p@a.example/")]
    out = fuse({"kind": "message", "components": {}, "observed_indicators": urls})
    structure = {"url_ip_host", "url_punycode_host", "url_embedded_credentials"}
    assert structure <= codes(out) and out["risk_level"] == "low"
    names = [s["code"] for s in out["signals"]]
    assert all(names.count(code) == 1 for code in structure)


def test_rule_hit_is_its_own_evidence_family():
    rule = [{"code": "rule_secret_request", "text": "Asks you to share an OTP, PIN, password or card detail", "matched": "share your OTP"}]
    alone = fuse({**message(), "rule_signals": rule})
    assert alone["risk_level"] == "medium" and "Asks you to share an OTP" in " ".join(alone["reasons"])
    # a rule plus the message model are two independent lines of evidence
    assert fuse({**message("scam"), "rule_signals": rule})["risk_level"] == "high"
    # several rules together are still one family
    two = rule + [{"code": "rule_secrecy", "text": "Tells you not to tell anyone", "matched": "tell no one"}]
    assert fuse({**message(), "rule_signals": two})["risk_level"] == "medium"


def test_rules_are_ignored_for_qr_only_text():
    rule = [{"code": "rule_secret_request", "text": "x", "matched": "y"}]
    out = fuse({**message(), "rule_signals": rule, "media": {"text_source": "qr_only"}})
    assert out["risk_level"] != "high" and not any(s["code"] == "rule_secret_request" for s in out["signals"])


def test_plain_otp_notice_is_downgraded_but_never_called_safe():
    notice = {"rule_notices": ["otp_notice"], "rule_signals": [], "observed_indicators": []}
    out = fuse({**message("scam", "OTP / Credential Theft"), **notice})
    assert out["risk_level"] == "low" and any("one-time-password notice" in text for text in out["limitations"])
    assert '"risk_level": "safe"' not in json.dumps(out)
    # a link, a phone number or a rule hit removes the downgrade
    with_link = {**notice, "observed_indicators": [{"type": "url", "normalized": "http://x.example/"}]}
    assert fuse({**message("scam", "OTP / Credential Theft"), **with_link})["risk_level"] == "medium"
    asked = {**notice, "rule_signals": [{"code": "rule_secret_request", "text": "Asks you to share an OTP", "matched": "share your OTP"}]}
    assert fuse({**message("scam", "OTP / Credential Theft"), **asked})["risk_level"] == "high"
