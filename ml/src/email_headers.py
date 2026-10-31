"""Email header analysis: who the message claims to be from, and what the receiving server claimed about it.

Everything here is read from the message itself. Authentication-Results, Received-SPF and similar headers are
claims written by whichever server added them, so they are reported as claims. Only `verify_dkim` (opt-in,
needs DNS) checks anything cryptographically, and even a pass proves the signing domain, not the sender's identity.
"""
from __future__ import annotations

import re
from functools import lru_cache
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses, parseaddr

MAX_RECEIVED = 30
MAX_HEADER_CHARS = 1000
_RESULT = re.compile(r"\b(spf|dkim|dmarc|arc)\s*=\s*([a-z]+)", re.I)
_PROPERTY = re.compile(r"\b(header\.d|header\.i|header\.from|smtp\.mailfrom|smtp\.helo|header\.s)\s*=\s*([^\s;]+)", re.I)
_IP = re.compile(r"\[?((?:\d{1,3}\.){3}\d{1,3}|[0-9a-f:]{3,39})\]?", re.I)


def _clip(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()[:MAX_HEADER_CHARS]


def _domain(address: str) -> str:
    return address.rsplit("@", 1)[1].strip(" <>").lower() if "@" in address else ""


@lru_cache(maxsize=1)
def _extractor():
    import tldextract
    return tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None)   # bundled snapshot, no network


@lru_cache(maxsize=4096)
def organizational_domain(domain: str) -> str:
    """Registered domain (example.co.in for mail.example.co.in). Offline: uses the bundled suffix snapshot."""
    domain = domain.strip(".").lower()
    if not domain:
        return ""
    try:
        result = _extractor()(domain)
        if result.domain and result.suffix:
            return f"{result.domain}.{result.suffix}"
    except Exception:  # library missing or snapshot unreadable: fall back to the last two labels
        pass
    return ".".join(domain.split(".")[-2:])


def _addresses(message, name: str) -> list[dict]:
    out = []
    for display, address in getaddresses([_clip(v) for v in message.get_all(name, [])]):
        if "@" in address:   # a comma inside an unquoted display name splits it into fragments with no "@"
            out.append({"display_name": display, "address": address.lower(), "domain": _domain(address)})
    return out


def parse_authentication_results(values: list[str]) -> list[dict]:
    """Split each Authentication-Results header into method, result and the properties it names.
    `authserv` is the server that wrote it: only a header added by your own receiving server is meaningful."""
    parsed = []
    for raw in values:
        parts = [p.strip() for p in _clip(raw).split(";") if p.strip()]
        if not parts:
            continue
        entry = {"authserv": parts[0].split()[0].lower() if parts[0] else "", "results": []}
        for part in parts[1:]:
            match = _RESULT.match(part)
            if not match:
                continue
            props = {k.lower(): v.strip("<>").lower() for k, v in _PROPERTY.findall(part)}
            entry["results"].append({"method": match.group(1).lower(), "result": match.group(2).lower(), "properties": props})
        parsed.append(entry)
    return parsed


def _dkim_signatures(message) -> list[dict]:
    sigs = []
    for raw in message.get_all("DKIM-Signature", []):
        tags = dict(re.findall(r"\b([a-z]{1,3})\s*=\s*([^;]*)", _clip(raw)))
        sigs.append({"domain": tags.get("d", "").strip().lower(), "selector": tags.get("s", "").strip(),
                     "algorithm": tags.get("a", "").strip(), "signed_headers": tags.get("h", "").replace(" ", "")[:300]})
    return sigs


def _received_chain(message) -> list[dict]:
    hops = []
    for raw in message.get_all("Received", [])[:MAX_RECEIVED]:
        text = _clip(raw)
        from_part = re.search(r"\bfrom\s+(\S+)", text, re.I)
        by_part = re.search(r"\bby\s+(\S+)", text, re.I)
        ips = [m for m in _IP.findall(text.split(";")[0]) if re.match(r"\d", m) or ":" in m]
        hops.append({"from": from_part.group(1) if from_part else "", "by": by_part.group(1) if by_part else "",
                     "ips": ips[:4], "timestamp": text.rsplit(";", 1)[1].strip() if ";" in text else ""})
    return hops


def analyze_message(message) -> dict:
    """Header evidence for a parsed email.message.EmailMessage. Never fetches anything."""
    sender = _addresses(message, "From")
    reply_to = _addresses(message, "Reply-To")
    return_path = _addresses(message, "Return-Path")
    auth = parse_authentication_results(message.get_all("Authentication-Results", []))
    sigs = _dkim_signatures(message)
    from_domain = sender[0]["domain"] if sender else ""
    flags = []

    def flag(code, detail):
        flags.append({"code": code, "detail": detail})

    if not sender:
        flag("missing_from", "No usable From address" + (": the header is present but malformed or empty." if message.get("From") else "."))
    if len(sender) > 1:
        flag("multiple_from", "More than one From address; mail clients show only one.")
    if sender:
        display = sender[0]["display_name"]
        shown = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", display)
        if shown and _domain(shown[0]) != from_domain:
            flag("display_name_address_mismatch", f"Display name shows {shown[0]} but the message is from {sender[0]['address']}.")
    org = organizational_domain
    if reply_to and from_domain and org(reply_to[0]["domain"]) != org(from_domain):
        flag("reply_to_differs", f"Replies go to {reply_to[0]['address']}, not the From domain {from_domain}.")
    if return_path and from_domain and return_path[0]["domain"] and org(return_path[0]["domain"]) != org(from_domain):
        flag("return_path_differs", f"Envelope sender domain {return_path[0]['domain']} differs from From domain {from_domain}.")
    if sigs and from_domain and not any(org(s["domain"]) == org(from_domain) for s in sigs if s["domain"]):
        flag("dkim_domain_not_aligned", "No DKIM signature is for the From domain; a signature by another domain says nothing about the sender.")
    if not sigs:
        flag("no_dkim_signature", "The message carries no DKIM signature.")
    claimed = {}
    for entry in auth:
        for res in entry["results"]:
            claimed.setdefault(res["method"], []).append({**res, "authserv": entry["authserv"]})
    for method in ("spf", "dkim", "dmarc"):
        for res in claimed.get(method, []):
            if res["result"] in ("fail", "softfail", "permerror", "temperror"):
                flag(f"{method}_{res['result']}_claimed", f"A header claims {method.upper()} {res['result']} (written by {res['authserv'] or 'unknown'}).")
    received_spf = [_clip(v)[:200] for v in message.get_all("Received-SPF", [])]
    return {
        "from": sender, "reply_to": reply_to, "return_path": return_path,
        "message_id": _clip(message.get("Message-ID")), "date": _clip(message.get("Date")),
        "subject": _clip(message.get("Subject")), "x_mailer": _clip(message.get("X-Mailer")),
        "received": _received_chain(message), "received_hops_total": len(message.get_all("Received", [])),
        "authentication_results": auth, "received_spf": received_spf, "dkim_signatures": sigs,
        "flags": flags,
        "verification": {"status": "not_performed",
                         "note": "SPF, DKIM and DMARC values above are claims inside the message, not verified by this system."},
    }


def analyze_bytes(raw: bytes) -> dict:
    return analyze_message(BytesParser(policy=policy.default).parsebytes(raw))


MAX_VERIFY_BYTES = 5 * 1024 * 1024


def apply_dkim_verification(headers: dict, raw: bytes, timeout: float = 5.0) -> dict:
    """Run the opt-in DKIM check and record the outcome on the analysis in place. Only a cryptographic
    `fail` adds a finding; `unavailable` and `no_signature` are reported, never treated as pass or fail."""
    outcome = verify_dkim(raw, timeout) if len(raw) <= MAX_VERIFY_BYTES else {"status": "skipped", "reason": "message too large to verify"}
    outcome["note"] = ("DKIM was verified cryptographically against the signer's published key. A pass shows who signed the message, "
                       "not that the sender is trustworthy. SPF and DMARC values remain claims inside the message.")
    headers["verification"] = outcome
    if outcome["status"] == "fail":
        headers["flags"].append({"code": "dkim_verification_failed",
                                 "detail": "The DKIM signature did not verify against the signer's published key."})
    return headers


def verify_dkim(raw: bytes, timeout: float = 5.0) -> dict:
    """Opt-in cryptographic DKIM check; fetches the signer's public key by DNS. `pass` proves the signing
    domain only. Reports status unavailable instead of guessing when the library or DNS is missing."""
    try:
        import dkim
    except ImportError:
        return {"status": "unavailable", "reason": "dkimpy is not installed"}
    if b"DKIM-Signature" not in raw[:200000] and b"dkim-signature" not in raw[:200000].lower():
        return {"status": "no_signature"}
    try:
        import dns.resolver
        resolver = dns.resolver.Resolver()
        resolver.lifetime = resolver.timeout = timeout

        def lookup(name, timeout=timeout):  # dkimpy passes bytes and expects a TXT record string back
            answer = resolver.resolve(name.decode() if isinstance(name, bytes) else name, "TXT")
            return b"".join(b"".join(r.strings) for r in answer)

        ok = dkim.verify(raw, dnsfunc=lookup)
        return {"status": "pass" if ok else "fail"}
    except Exception as error:  # DNS failure, malformed signature: unverified, not "fail"
        return {"status": "unavailable", "reason": type(error).__name__}
