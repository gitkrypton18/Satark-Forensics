"""Concrete, explainable checks on one web address, with no network access.

Returns a short checklist (what was examined and what was found) plus the signals the risk fusion can use. Nothing
here proves a page is genuine or fake: a recognised domain only confirms whose name it is, and an unrecognised one
only means we cannot tell who runs it.
"""
from __future__ import annotations

import ipaddress
import re
import unicodedata
from urllib.parse import urlsplit

from app.services import trusted_domains

TWO_PART_SUFFIXES = {"co.in", "org.in", "net.in", "gov.in", "nic.in", "ac.in", "edu.in", "res.in", "firm.in", "ind.in",
                     "co.uk", "org.uk", "com.au", "co.nz", "co.za", "com.br"}
# Names that scammers imitate. A whole word of the address (split on - . _ digits) matching one of these, on a domain
# that is not recognised, is the classic "sbi-kyc-update.xyz" pattern.
BRANDS = {
    "sbi": "SBI", "hdfc": "HDFC Bank", "hdfcbank": "HDFC Bank", "icici": "ICICI Bank", "icicibank": "ICICI Bank",
    "axisbank": "Axis Bank", "kotak": "Kotak", "pnb": "PNB", "canarabank": "Canara Bank", "bankofbaroda": "Bank of Baroda",
    "paytm": "Paytm", "phonepe": "PhonePe", "gpay": "Google Pay", "googlepay": "Google Pay", "bhim": "BHIM", "npci": "NPCI",
    "irctc": "IRCTC", "uidai": "Aadhaar (UIDAI)", "aadhaar": "Aadhaar", "incometax": "Income Tax", "epfo": "EPFO",
    "amazon": "Amazon", "flipkart": "Flipkart", "jio": "Jio", "airtel": "Airtel", "vodafone": "Vodafone", "bsnl": "BSNL",
    "paypal": "PayPal", "netflix": "Netflix", "microsoft": "Microsoft", "apple": "Apple", "google": "Google",
    "facebook": "Facebook", "instagram": "Instagram", "whatsapp": "WhatsApp", "dtdc": "DTDC", "bluedart": "Blue Dart",
    "delhivery": "Delhivery", "indiapost": "India Post", "fastag": "FASTag", "parivahan": "Parivahan",
}
FREE_HOSTING = (
    "vercel.app", "netlify.app", "github.io", "pages.dev", "workers.dev", "blogspot.com", "weebly.com", "wixsite.com",
    "firebaseapp.com", "web.app", "herokuapp.com", "glitch.me", "000webhostapp.com", "sites.google.com", "ngrok.io",
    "ngrok-free.app", "onrender.com", "replit.app", "repl.co", "carrd.co", "webflow.io", "framer.app", "trycloudflare.com",
)
SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "cutt.ly", "is.gd", "rb.gy", "shorturl.at", "goo.gl", "ow.ly", "rebrand.ly",
              "tiny.cc", "buff.ly", "bl.ink", "short.io", "s.id", "t.ly", "lnkd.in")
RISKY_TLDS = {"xyz", "top", "click", "zip", "mov", "icu", "buzz", "gq", "tk", "ml", "cf", "ga", "work", "rest", "country",
              "monster", "cyou", "sbs", "support", "cam", "loan", "men", "kim"}
_SEGMENT = re.compile(r"[-._0-9]+")


def _edit_distance_one(a: str, b: str) -> bool:
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    short, long = (a, b) if len(a) < len(b) else (b, a)
    return any(long[:i] + long[i + 1:] == short for i in range(len(long)))


def registrable(host: str) -> str:
    labels = host.split(".")
    if len(labels) >= 3 and ".".join(labels[-2:]) in TWO_PART_SUFFIXES:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def _matches(host: str, domains: tuple[str, ...]) -> str | None:
    return next((d for d in domains if host == d or host.endswith("." + d)), None)


def _match_brand(host: str) -> str | None:
    base = registrable(host).rsplit(".", 1)[0] if "." in registrable(host) else host
    words = [w for w in _SEGMENT.split(host.rsplit(".", 1)[0] if "." in host else host) if w]
    for word in words + ([base.replace("-", "")] if base else []):
        if word in BRANDS:
            return BRANDS[word]
        if len(word) >= 5:
            for brand, name in BRANDS.items():
                if len(brand) >= 5 and _edit_distance_one(word, brand):
                    return name
    return None


# Letters from other alphabets that look like Latin ones. Not exhaustive; enough for the usual brand look-alikes.
_CONFUSABLES = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j", "ѕ": "s", "һ": "h", "ԁ": "d",
    "ԛ": "q", "ԝ": "w", "к": "k", "м": "m", "н": "h", "т": "t", "в": "b", "ո": "n", "ս": "u", "ꭲ": "i",
    "ο": "o", "α": "a", "ν": "v", "ι": "i", "ρ": "p", "τ": "t", "κ": "k", "υ": "u", "ε": "e", "ɡ": "g", "ı": "i", "ɑ": "a", "ƅ": "b",
})
_LEET = str.maketrans({"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "$": "s", "@": "a", "7": "t"})


def _scripts(host: str) -> set[str]:
    out = set()
    for ch in host:
        if ch.isalpha():
            out.add(unicodedata.name(ch, "UNKNOWN").split(" ")[0])
    return out


def _imitation(host: str) -> tuple[str, str] | None:
    """(brand, how) when the host copies a known name, by spelling, look-alike letters or digits for letters."""
    name = _match_brand(host)
    if name:
        return name, "uses or closely copies the name"
    skeleton = host.translate(_CONFUSABLES)
    if skeleton != host and (name := _match_brand(skeleton)):
        return name, "uses look-alike letters from another alphabet to copy the name"
    shapes = skeleton.replace("rn", "m").replace("vv", "w")     # "paytrn" reads as "paytm"
    if shapes != skeleton and (name := _match_brand(shapes)):
        return name, "uses letter pairs that look like other letters to copy the name"
    leet = skeleton.translate(_LEET)
    if leet != skeleton and (name := _match_brand(leet)):
        return name, "swaps digits for letters to copy the name"
    return None


def analyse(url: str) -> dict:
    try:
        parts = urlsplit(url if "://" in url else "http://" + url)
        host = (parts.hostname or "").lower().rstrip(".")
    except ValueError:
        return {"host": "", "checks": [], "signals": [], "owner": None}
    if host.startswith("xn--") or ".xn--" in host:
        try:
            host = host.encode("ascii").decode("idna")     # show and judge the letters a person would actually see
        except UnicodeError:
            pass
    mixed = None
    if not host.isascii():
        # A whole name in one alphabet (Hindi, Gujarati, Russian...) is legitimate. The trick is one label that mixes
        # alphabets, such as a Cyrillic "a" inside a Latin word. A name made wholly of look-alike letters is caught by
        # the imitation check below, which compares it with known names.
        mixed = any(len(_scripts(label)) > 1 for label in host.split("."))
    checks: list[dict] = []
    signals: list[tuple[str, str, str]] = []   # (code, strength, text)
    scheme = parts.scheme.lower()

    checks.append({"label": "Connection", "status": "ok" if scheme == "https" else "warn",
                   "detail": "Uses HTTPS (encrypted)." if scheme == "https" else
                   "Plain HTTP: anything typed on this page can be read on the way."})
    if scheme == "http":
        signals.append(("url_plain_http", "weak", "The link does not use an encrypted (HTTPS) connection"))

    try:
        ipaddress.ip_address(host)
        is_ip = True
    except ValueError:
        is_ip = False
    owner = trusted_domains.owner_of(host) if trusted_domains.is_trusted(host) else None

    if owner:
        checks.append({"label": "Whose domain", "status": "ok",
                       "detail": f"{registrable(host)} is a recognised official domain: {owner}. That confirms the name, not that this particular page is genuine."})
    elif is_ip:
        checks.append({"label": "Whose domain", "status": "warn", "detail": "The address is a raw IP number, not a name. Ordinary sites and banks do not use these."})
    else:
        checks.append({"label": "Whose domain", "status": "note",
                       "detail": f"{registrable(host)} is not on our list of recognised domains, so we cannot tell who runs it."})

    imitation = None if owner or is_ip else _imitation(host)
    if imitation:
        imitated, how = imitation
        checks.append({"label": "Imitation of a known name", "status": "warn",
                       "detail": f"The address {how} '{imitated}' but this is not {imitated}'s own domain."})
        signals.append(("url_brand_lookalike", "moderate", f"The address imitates {imitated} but is not its real domain"))
    else:
        checks.append({"label": "Imitation of a known name", "status": "ok",
                       "detail": "Does not copy the name of a well-known bank, payment app, agency or brand."})

    if mixed:
        checks.append({"label": "Letters in the name", "status": "warn",
                       "detail": "The domain name uses letters from more than one alphabet or non-English letters that can pass for English ones."})
        signals.append(("url_mixed_script", "moderate", "The domain uses look-alike letters from another alphabet"))

    shortener = _matches(host, SHORTENERS)
    free_host = _matches(host, FREE_HOSTING)
    if shortener:
        checks.append({"label": "Hosting", "status": "note", "detail": f"{shortener} is a link shortener: the real destination is hidden until you open it."})
        signals.append(("url_shortener", "weak", "The link is shortened, so its real destination is hidden"))
    elif free_host:
        checks.append({"label": "Hosting", "status": "note", "detail": f"Sits on {free_host}, a free hosting service anyone can publish on. Its name tells you nothing about who made the page."})
        signals.append(("url_free_hosting", "weak", f"The page is on a free hosting service ({free_host})"))
    else:
        checks.append({"label": "Hosting", "status": "ok", "detail": "Not a link shortener or a free hosting service."})

    shape = []
    labels = host.split(".")
    base = registrable(host).split(".")[0]
    if "xn--" in host:
        shape.append("uses punycode (look-alike characters)")
    if parts.username or parts.password:
        shape.append("has a username or password hidden in the address")
    if base.count("-") >= 3:
        shape.append("has many hyphens in the name")
    if len(labels) - len(registrable(host).split(".")) >= 3:
        shape.append("has a very long chain of sub-names")
    if len(url) > 100:
        shape.append("is unusually long")
    if shape:
        checks.append({"label": "Shape of the address", "status": "warn", "detail": "The address " + ", ".join(shape) + "."})
        # punycode and embedded credentials already raise their own signal in the risk fusion
        extra = [x for x in shape if not x.startswith(("uses punycode", "has a username"))]
        if extra:
            signals.append(("url_odd_shape", "weak", "The address has an unusual shape: " + ", ".join(extra)))
    else:
        checks.append({"label": "Shape of the address", "status": "ok", "detail": "Normal structure."})

    tld = labels[-1] if labels else ""
    if tld in RISKY_TLDS and not owner:
        checks.append({"label": "Domain ending", "status": "note", "detail": f".{tld} is cheap to register and often used in scams (many sites on it are harmless)."})
        signals.append(("url_risky_tld", "weak", f"The domain ends in .{tld}, common in scam links"))
    else:
        checks.append({"label": "Domain ending", "status": "ok", "detail": f".{tld}" if tld else "n/a"})

    return {"host": host, "checks": checks, "signals": signals, "owner": owner}
