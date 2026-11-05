"""Rule-based checks for a phone number, an SMS sender header or a UPI ID.

A number or ID on its own proves very little, so the answer is usually 'few signs' or 'no signs found' and says so.
The level rises only when the person also tells us what the sender claims to be (bank, police, courier...) and the
channel does not fit that claim: banks do not message from personal mobile numbers, and police do not arrest by
video call. No reputation data is used or invented here; a shared scam registry is a separate, moderated feature.
Output never contains the full value: phone numbers are shown with the last two digits only.
"""
from __future__ import annotations

import re

CLAIMS = ("none", "bank", "police_or_government", "courier", "prize_or_job", "family_or_friend")
HEADER = re.compile(r"^(?:[A-Z]{2}-)?[A-Z0-9]{3,6}(?:-[STPG])?$")
UPI = re.compile(r"^[A-Za-z0-9._\-]{2,64}@[A-Za-z]{2,32}$")
# Handles issued by the major banks and payment apps. Not exhaustive: an unknown handle is a weak signal only.
KNOWN_HANDLES = {
    "ybl", "ibl", "axl", "okaxis", "oksbi", "okhdfcbank", "okicici", "paytm", "apl", "upi", "sbi", "hdfcbank", "icici",
    "axisbank", "pnb", "boi", "cnrb", "unionbank", "kotak", "indus", "federal", "yesbank", "idfcbank", "airtel", "jio",
    "fbl", "rbl", "aubank", "postbank", "ikwik", "freecharge", "pingpay", "waicici", "wahdfcbank", "waaxis", "wasbi",
}
SCAMMY_NAME = re.compile(r"(?i)refund|support|care|helpdesk|kyc|reward|prize|lottery|cashback|loan|verify|customer|"
                         r"claim|official|service|bonus|recover")
LEVEL_BY = {"strong": "high", "moderate": "medium", "weak": "low"}


def _signal(source: str, strength: str, text: str) -> dict:
    return {"source": source, "family": "identifier", "strength": strength, "text": text}


def _level(signals: list[dict]) -> str:
    for strength in ("strong", "moderate", "weak"):
        if any(s["strength"] == strength for s in signals):
            return LEVEL_BY[strength]
    return "insufficient_evidence"


def _claim_signals(claim: str, channel_is_personal_mobile: bool) -> list[dict]:
    out: list[dict] = []
    if claim == "bank" and channel_is_personal_mobile:
        out.append(_signal("rules", "moderate", "Banks contact customers from named sender IDs or official numbers on your "
                           "card and website, not from personal mobile numbers."))
    if claim == "police_or_government":
        out.append(_signal("rules", "strong" if channel_is_personal_mobile else "moderate",
                           "Police, CBI, customs and courts do not arrest or fine people over phone, WhatsApp or video "
                           "calls, and never ask for money to close a case. Hang up and call 1930 or your local police."))
    if claim == "prize_or_job":
        out.append(_signal("rules", "moderate", "Unexpected prize, task or job offers that ask you to pay or earn by "
                           "liking, rating or investing are a common fraud."))
    if claim == "courier" and channel_is_personal_mobile:
        out.append(_signal("rules", "weak", "Courier companies send tracking updates from named sender IDs; a personal "
                           "number asking for a fee or a link is a common trick."))
    if claim == "family_or_friend":
        out.append(_signal("rules", "moderate", "A message from an 'unknown number' saying it is a relative in trouble and "
                           "asking for money is a known fraud. Call the person on the number you already have."))
    return out


def check_phone(value: str, claim: str = "none") -> tuple[list[dict], str]:
    raw = re.sub(r"[\s\-().]", "", value)
    digits = re.sub(r"\D", "", raw)
    signals: list[dict] = []
    international = raw.startswith("+") and not raw.startswith("+91") or raw.startswith("00") and not raw.startswith("0091")
    national = digits[2:] if digits.startswith("91") and len(digits) == 12 else digits.lstrip("0") if len(digits) == 11 else digits
    mobile = bool(re.fullmatch(r"[6-9]\d{9}", national)) and not international
    if international:
        signals.append(_signal("rules", "weak", "An international number. Unexpected calls or WhatsApp messages from abroad "
                               "are a common way job, investment and impersonation scams start."))
    elif not mobile and not re.fullmatch(r"(1800|1860)\d{6,8}|140\d{7}", national):
        signals.append(_signal("rules", "weak", "This does not look like a normal Indian mobile number, so check you typed it correctly."))
    if re.fullmatch(r"140\d{7}", national):
        signals.append(_signal("rules", "weak", "Numbers starting 140 are used for promotional calls."))
    if re.search(r"(\d)\1{6,}", national):
        signals.append(_signal("rules", "weak", "The digits repeat in an unusual pattern."))
    signals += _claim_signals(claim, channel_is_personal_mobile=mobile or international)
    shown = f"…{digits[-2:]}" if len(digits) >= 2 else ""
    return signals, shown


def check_sender(value: str, claim: str = "none") -> tuple[list[dict], str]:
    cleaned = value.strip().upper()
    signals: list[dict] = []
    if re.fullmatch(r"\+?[\d\s\-]{8,15}", cleaned):
        return check_phone(cleaned, claim)
    if not HEADER.match(cleaned):
        signals.append(_signal("rules", "weak", "Official SMS sender IDs are short codes such as AB-HDFCBK-S. This one has an unusual format."))
    if claim == "bank" and "-" not in cleaned:
        signals.append(_signal("rules", "weak", "Registered sender IDs usually carry a two-letter region prefix and a suffix "
                               "(for example VK-HDFCBK-S). A bare name can be set by anyone on some routes; check inside your bank's app."))
    signals += _claim_signals(claim, channel_is_personal_mobile=False)
    return signals, cleaned


def check_upi(value: str, claim: str = "none") -> tuple[list[dict], str]:
    cleaned = value.strip()
    if not UPI.match(cleaned):
        return [_signal("rules", "weak", "This is not a valid UPI ID. A UPI ID looks like name@bank.")], "[UPI]"
    name, handle = cleaned.rsplit("@", 1)
    signals: list[dict] = []
    if handle.lower() not in KNOWN_HANDLES:
        signals.append(_signal("rules", "weak", f"The handle '@{handle.lower()}' is not one of the common bank or app handles."))
    if SCAMMY_NAME.search(name):
        signals.append(_signal("rules", "moderate", "The ID contains words such as support, refund, KYC or reward. Real "
                               "banks and agencies do not collect money through a personal-looking UPI ID."))
    signals.append(_signal("rules", "weak", "You never need to enter your UPI PIN to receive money. If a request asks for it, stop."))
    signals += _claim_signals(claim, channel_is_personal_mobile=False)
    return signals, f"[UPI @{handle.lower()}]"


CHECKS = {"phone": check_phone, "sender": check_sender, "upi": check_upi}
# The always-present UPI PIN reminder should not raise the level on its own.
_REMINDER_ONLY = {"You never need to enter your UPI PIN to receive money. If a request asks for it, stop."}


def lookup(kind: str, value: str, claim: str = "none") -> dict:
    if kind not in CHECKS:
        raise ValueError("kind must be phone, sender or upi")
    if claim not in CLAIMS:
        claim = "none"
    signals, shown = CHECKS[kind](value[:80], claim)
    scoring = [s for s in signals if s["text"] not in _REMINDER_ONLY]
    level = _level(scoring)
    reasons = [s["text"] for s in sorted(signals, key=lambda s: ("strong", "moderate", "weak").index(s["strength"]))][:5]
    if level == "insufficient_evidence":
        reasons.insert(0, "No warning signs in the number or ID itself. That is not a guarantee: a scammer can use a normal-looking number.")
    return {
        "level": level,
        "reasons": reasons,
        "scam_type": None,
        "kind": kind,
        "shown_as": shown,
        "indicators": [],
        "qr_codes": [],
        "header_flags": [],
        "evidence": [{"source": s["source"], "family": s["family"], "strength": s["strength"]} for s in scoring][:12],
        "limitations": [
            "This looks only at the form of the number or ID and what it claims to be. It does not know whether the "
            "number has been reported by others, and it never says a number is safe.",
        ],
        "review_required": False,
        "stored": False,
    }
