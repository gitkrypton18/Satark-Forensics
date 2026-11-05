"""Local-only reader and masker for Android "SMS Backup & Restore" XML files.

Privacy rules enforced here (see docs/PRIVACY.md):
  * Only <sms> elements are read. <mms> (attachments) and call logs are never parsed.
  * Outgoing messages are dropped. Ordinary-number senders saved as contacts are dropped as personal.
  * The XML is streamed and each element is released straight away; the raw file is never copied.
  * `mask_text` is the only form of message text that may be written to disk or shown. Raw text exists only in memory
    while a message is being analysed.
"""
from __future__ import annotations

import hashlib
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

# --- masking ------------------------------------------------------------------------------------------------------

_URL = re.compile(r"(?i)\b((?:https?://|www\.)[^\s<>\"']+)")
_EMAIL = re.compile(r"(?i)\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
_UPI = re.compile(r"(?i)\b[\w.\-]{2,}@[a-z]{2,15}\b")
_PHONE = re.compile(r"(?<![\w])(?:\+?91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
_ACCT_MASKED = re.compile(r"(?i)\b(?:a/c|acct?|account|card)\s*(?:no\.?|number|#)?\s*[:\-]?\s*[xX*]*\d{2,}\b")
_ACCT_X = re.compile(r"(?i)\b[xX*]{2,}\d{3,6}\b")
_LONG_DIGITS = re.compile(r"(?<!\d)\d{9,18}(?!\d)")
_OTP_CONTEXT = re.compile(r"(?i)\b(otp|one[\s-]?time|passcode|verification code|security code|pin|cvv|code)\b|ओटीपी|ઓટીપી")
_SHORT_DIGITS = re.compile(r"(?<![\w.])\d{4,8}(?![\w.])")
_NAME = re.compile(r"(?i)\b(dear|hi|hello|mr\.?|mrs\.?|ms\.?|shri|smt)\s+([A-Z][a-zA-Z]{2,})")


def _mask_url(match: re.Match[str]) -> str:
    url = match.group(1).rstrip(".,;)")
    host = re.sub(r"^(?i:https?://)", "", url).split("/")[0].split("?")[0]
    host = host.split("@")[-1]   # drop embedded credentials
    return f"[URL:{host.lower()}]"


def mask_text(text: str) -> str:
    """Replace identifying or secret-bearing fragments. Keeps wording and link hosts so patterns stay reviewable."""
    out = _URL.sub(_mask_url, text)
    out = _EMAIL.sub("[EMAIL]", out)
    out = _UPI.sub("[UPI]", out)
    out = _PHONE.sub("[PHONE]", out)
    out = _ACCT_MASKED.sub("[ACCT]", out)
    out = _ACCT_X.sub("[ACCT]", out)
    out = _LONG_DIGITS.sub("[NUM]", out)
    if _OTP_CONTEXT.search(out):
        out = _SHORT_DIGITS.sub("[OTP]", out)
    out = _NAME.sub(lambda m: f"{m.group(1)} [NAME]", out)
    return out


def mask_sender(address: str) -> str:
    """Named senders (HDFCBK) are not personal; a phone number is reduced to its last two digits."""
    if re.search(r"[A-Za-z]", address):
        return address.upper()
    digits = re.sub(r"\D", "", address)
    return f"[PHONE…{digits[-2:]}]" if len(digits) > 6 else address


# --- parsing ------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Message:
    sender: str          # raw address, kept in memory only
    sender_kind: str     # alpha_header | short_code | phone_number
    date_ms: int
    body: str            # raw text, kept in memory only
    key: str


_BUSINESS_HINT = re.compile(
    r"(?i)otp|one[\s-]?time|bank|a/c|account|upi|kyc|pan\b|aadhaar|loan|credit|debit|refund|prize|won\b|winner|"
    r"blocked|suspend|click|link|http|www\.|\.com|\.in/|pay(?:ment|tm)?\b|recharge|bill|delivery|parcel|courier|"
    r"police|court|arrest|customs|electricity|insurance|invest|earn|job|lottery|gift|offer")


def sender_kind(address: str) -> str:
    if re.search(r"[A-Za-z]", address):
        return "alpha_header"
    digits = re.sub(r"\D", "", address)
    return "short_code" if len(digits) <= 6 else "phone_number"


def _digest(address: str, date_ms: int, body: str) -> str:
    return hashlib.sha256(f"{address}\x1f{date_ms // 1000}\x1f{body}".encode("utf-8")).hexdigest()


def iter_messages(paths: list[Path], *, stats: dict | None = None) -> Iterator[Message]:
    """Stream inbound, non-personal SMS from one or more backup files, de-duplicated across files."""
    stats = stats if stats is not None else {}
    for name in ("files", "sms_seen", "mms_skipped", "outgoing_dropped", "personal_dropped",
                 "duplicates_dropped", "empty_dropped", "kept"):
        stats.setdefault(name, 0)
    seen: set[str] = set()
    for path in paths:
        stats["files"] += 1
        for _, element in ET.iterparse(path, events=("end",)):
            tag = element.tag
            if tag == "mms":
                stats["mms_skipped"] += 1
                element.clear()
                continue
            if tag != "sms":
                continue
            stats["sms_seen"] += 1
            attrs = dict(element.attrib)
            element.clear()
            if attrs.get("type") != "1":
                stats["outgoing_dropped"] += 1
                continue
            address = (attrs.get("address") or "").strip()
            body = (attrs.get("body") or "").strip()
            if not address or len(body) < 3:
                stats["empty_dropped"] += 1
                continue
            kind = sender_kind(address)
            contact = (attrs.get("contact_name") or "").strip()
            saved_contact = contact not in ("", "(Unknown)", "null")
            if kind == "phone_number" and (saved_contact or not _BUSINESS_HINT.search(body)):
                stats["personal_dropped"] += 1
                continue
            try:
                date_ms = int(attrs.get("date") or 0)
            except ValueError:
                date_ms = 0
            key = _digest(address, date_ms, body)
            if key in seen:
                stats["duplicates_dropped"] += 1
                continue
            seen.add(key)
            stats["kept"] += 1
            yield Message(address, kind, date_ms, body, key)
