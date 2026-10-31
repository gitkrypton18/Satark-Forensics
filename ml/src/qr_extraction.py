"""Decode QR codes from images and PDF pages, and describe what each one contains.

Decoding is local (zxing-cpp). Nothing is fetched: a URL inside a QR code is only reported, never opened.
The result always says whether scanning ran, so "no QR codes" is never confused with "could not scan".
"""
from __future__ import annotations

import re
from urllib.parse import parse_qs, unquote, urlsplit

MAX_CODES = 20          # per file; more than this is reported, not silently dropped
MAX_PAYLOAD = 2048      # characters kept per code
PDF_MAX_PAGES = 20
PDF_ZOOM = 2.0
_CONTROL = re.compile(r"[\x00-\x1f\x7f�]")


def available() -> bool:
    try:
        import zxingcpp  # noqa: F401
    except ImportError:
        return False
    return True


def clean_payload(raw: str) -> str:
    """Real-world codes carry stray tabs, newlines and broken bytes around the content. Remove them
    (they are not part of any URL) without touching the content itself."""
    return _CONTROL.sub("", raw).strip()[:MAX_PAYLOAD]


def classify_payload(raw: str) -> dict:
    """What a decoded payload is, with the fields an investigator cares about. No network access."""
    text = clean_payload(raw)
    lowered = text.lower()
    info: dict = {"payload": text, "kind": "text"}
    if lowered.startswith(("http://", "https://")):
        info["kind"] = "url"
    elif lowered.startswith("upi://"):
        # UPI payment request: upi://pay?pa=<payee VPA>&pn=<name>&am=<amount>&tn=<note>
        query = parse_qs(urlsplit(text).query)
        pick = lambda key: unquote(query[key][0]) if query.get(key) else None  # noqa: E731
        info["kind"] = "upi_payment"
        info["parsed"] = {"payee": pick("pa"), "name": pick("pn"), "amount": pick("am"),
                          "currency": pick("cu"), "note": pick("tn"), "merchant_code": pick("mc")}
    elif lowered.startswith(("tel:", "sms:", "smsto:")):
        info["kind"] = "phone_or_sms"
    elif lowered.startswith("mailto:"):
        info["kind"] = "email"
    elif lowered.startswith("wifi:"):
        info["kind"] = "wifi"
    elif lowered.startswith("otpauth://"):
        info["kind"] = "otp_secret"   # a login-code secret: should never be shared via a QR image
    elif lowered.startswith("begin:vcard"):
        info["kind"] = "contact"
    elif re.match(r"^[a-z][a-z0-9+.-]*://", lowered):
        info["kind"] = "other_uri"
    return info


def _decode(image) -> list[dict]:
    import zxingcpp
    found = []
    for barcode in zxingcpp.read_barcodes(image):
        if not barcode.text:
            continue
        item = classify_payload(barcode.text)
        item["format"] = getattr(barcode.format, "name", str(barcode.format))  # .name is stable; str() varies by version
        pos = barcode.position
        item["position"] = [pos.top_left.x, pos.top_left.y, pos.bottom_right.x, pos.bottom_right.y]
        found.append(item)
    return found


def _unavailable(reason: str) -> dict:
    return {"status": "unavailable", "reason": reason, "codes": []}


def _finish(codes: list[dict], notes: list[str]) -> dict:
    unique, seen = [], set()
    for code in codes:
        if code["payload"] in seen:
            continue
        seen.add(code["payload"])
        unique.append(code)
    truncated = len(unique) > MAX_CODES
    return {"status": "ok", "codes": unique[:MAX_CODES], "truncated": truncated,
            "found": len(unique), "notes": notes}


def scan_image(path) -> dict:
    """Scan one image file. Never raises: failure is reported in the returned status."""
    if not available():
        return _unavailable("zxing-cpp is not installed")
    try:
        from PIL import Image
        with Image.open(path) as image:
            image.load()
            return _finish(_decode(image), [])
    except Exception as error:  # a corrupt image must not hide the OCR result
        return {"status": "failed", "reason": type(error).__name__, "codes": []}


def scan_pdf(path) -> dict:
    """Render each page (up to PDF_MAX_PAGES) and scan it. Never raises."""
    if not available():
        return _unavailable("zxing-cpp is not installed")
    try:
        try:
            import pymupdf as fitz  # current name; `fitz` is deprecated
        except ImportError:
            import fitz
        from PIL import Image
        codes, notes = [], []
        with fitz.open(path) as document:
            total = len(document)
            for index, page in enumerate(document):
                if index >= PDF_MAX_PAGES:
                    notes.append(f"Only the first {PDF_MAX_PAGES} of {total} pages were scanned.")
                    break
                pixmap = page.get_pixmap(matrix=fitz.Matrix(PDF_ZOOM, PDF_ZOOM), alpha=False)
                image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
                for code in _decode(image):
                    code["page"] = index + 1
                    codes.append(code)
        return _finish(codes, notes)
    except Exception as error:
        return {"status": "failed", "reason": type(error).__name__, "codes": []}
