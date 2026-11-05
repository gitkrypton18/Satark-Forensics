import json

from app.services.identifier_check import lookup


def level(kind, value, claim="none"):
    return lookup(kind, value, claim)["level"]


def test_ordinary_mobile_number_has_no_signs_but_is_never_called_safe():
    out = lookup("phone", "+91 98765 43210")
    assert out["level"] == "insufficient_evidence"
    assert "not a guarantee" in out["reasons"][0]
    assert '"safe"' not in json.dumps(out).lower().replace("never says a number is safe", "")


def test_full_number_is_never_echoed():
    out = lookup("phone", "9876543210")
    assert "98765" not in json.dumps(out) and out["shown_as"] == "…10"


def test_bank_claim_from_a_personal_mobile_is_medium():
    assert level("phone", "9812345678", "bank") == "medium"


def test_police_claim_from_a_mobile_is_high():
    out = lookup("phone", "+919812345678", "police_or_government")
    assert out["level"] == "high" and any("video calls" in r for r in out["reasons"])


def test_international_number_alone_is_only_a_weak_signal():
    assert level("phone", "+84 912 345 678") == "low"
    assert level("phone", "+84 912 345 678", "prize_or_job") == "medium"


def test_bank_message_from_a_named_header_is_not_penalised():
    assert level("sender", "VK-HDFCBK-S", "bank") == "insufficient_evidence"
    assert level("sender", "9812345678", "bank") == "medium"


def test_upi_scammy_name_is_medium_but_the_pin_reminder_alone_is_not():
    assert level("upi", "kyc.refund.support@ybl") == "medium"
    plain = lookup("upi", "rahul@okaxis")
    assert plain["level"] == "insufficient_evidence" and plain["shown_as"] == "[UPI @okaxis]"
    assert "rahul" not in json.dumps(plain)


def test_invalid_input_and_unknown_claim_are_handled():
    assert level("upi", "not-a-upi") == "low"
    assert level("phone", "12", "unknown_claim") == "low"
