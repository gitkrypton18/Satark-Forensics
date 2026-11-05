"""Domains whose names can only be controlled by the organisation they belong to.

The link model reads the shape of an address and cannot know who owns a domain, so it flagged official links
(play.google.com, amazon.in, jio.com, *.bank.in, *.gov.in) in 25% of a real inbox. A link to one of these hosts is not
scored by that model. This is a statement about the domain, never about the page or the message around it: a scam
message can still point to a real site, and the text models and rules still run on the message.

Rules for adding a domain: the owner must control every subdomain (so no hosting, sites, forms, storage or
link-shortening platforms), and the name must be the owner's own, not merely similar. Matching is on a dot boundary,
so 'google.com.evil.example' and 'notamazon.in' do not match.
"""
from __future__ import annotations

# Every subdomain belongs to the owner.
TRUSTED_SUFFIXES = (
    # Restricted Indian namespaces: registrations need government or regulator verification.
    "gov.in", "nic.in", "bank.in", "fin.in",
    # Brand top-level domain operated by Reliance Jio.
    "jio",
    # Telecom, payments, travel, retail, platforms.
    "jio.com", "airtel.in", "airtelxstream.in", "wynk.in", "phonepe.com", "phon.pe", "paytm.com", "npci.org.in",
    "bhimupi.org.in", "irctc.co.in", "amazon.in", "amazon.com", "flipkart.com", "youtube.com", "youtu.be",   # youtu.be only redirects to youtube.com: the owner's own short domain, not an open shortener
    "microsoft.com", "apple.com", "whatsapp.com", "wikipedia.org",
    # Large banks with their own legacy domains.
    "sbi.co.in", "onlinesbi.sbi", "hdfcbank.com", "icicibank.com", "axisbank.com", "kotak.com", "pnbindia.in",
    "bankofbaroda.in", "canarabank.com",
)
# Single hosts on shared domains, where other subdomains are not the owner's.
TRUSTED_HOSTS = (
    "play.google.com", "apps.apple.com", "accounts.google.com", "pay.google.com", "mail.google.com", "www.google.com",
    "support.google.com", "myaccount.google.com", "gemini.google.com",
)
TRUSTED_SUFFIXES = TRUSTED_SUFFIXES + ("claude.ai", "anthropic.com", "openai.com", "chatgpt.com", "linkedin.com")


# Plain-language owner names for the explanation. Longest matching suffix wins; unlisted entries get a generic label.
OWNERS = {
    "gov.in": "Government of India", "nic.in": "Government of India (NIC)", "bank.in": "a bank (the restricted .bank.in namespace)",
    "fin.in": "a regulated financial institution (.fin.in)", "irctc.co.in": "Indian Railways (IRCTC)",
    "indianrail.gov.in": "Indian Railways", "jio": "Jio", "jio.com": "Jio", "airtel.in": "Airtel", "phonepe.com": "PhonePe",
    "phon.pe": "PhonePe", "paytm.com": "Paytm", "npci.org.in": "NPCI (UPI)", "amazon.in": "Amazon", "amazon.com": "Amazon",
    "flipkart.com": "Flipkart", "youtube.com": "Google (YouTube)", "youtu.be": "Google (YouTube)", "microsoft.com": "Microsoft",
    "apple.com": "Apple", "whatsapp.com": "WhatsApp (Meta)", "wikipedia.org": "Wikimedia", "sbi.co.in": "State Bank of India",
    "onlinesbi.sbi": "State Bank of India", "hdfcbank.com": "HDFC Bank", "icicibank.com": "ICICI Bank", "axisbank.com": "Axis Bank",
    "kotak.com": "Kotak", "claude.ai": "Anthropic", "anthropic.com": "Anthropic", "openai.com": "OpenAI", "chatgpt.com": "OpenAI",
    "linkedin.com": "LinkedIn (Microsoft)", "play.google.com": "Google Play", "apps.apple.com": "Apple App Store",
    "gemini.google.com": "Google (Gemini)", "www.google.com": "Google", "accounts.google.com": "Google", "mail.google.com": "Google (Gmail)",
    "pay.google.com": "Google Pay", "support.google.com": "Google", "myaccount.google.com": "Google",
}


def owner_of(host: str) -> str:
    host = host.lower().rstrip(".")
    best = max((d for d in OWNERS if host == d or host.endswith("." + d)), key=len, default=None)
    return OWNERS[best] if best else "an organisation on our trusted list"


def host_of(url: str) -> str:
    rest = url.split("://", 1)[-1]
    rest = rest.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    rest = rest.rsplit("@", 1)[-1]
    if rest.startswith("["):          # IPv6 literal: never trusted
        return ""
    return rest.rsplit(":", 1)[0].lower().rstrip(".") if rest.count(":") == 1 else rest.lower().rstrip(".")


def is_trusted(url_or_host: str) -> bool:
    host = host_of(url_or_host) if "/" in url_or_host or "://" in url_or_host else url_or_host.lower().rstrip(".")
    if not host or host.replace(".", "").isdigit():
        return False
    if host in TRUSTED_HOSTS:
        return True
    return any(host == d or host.endswith("." + d) for d in TRUSTED_SUFFIXES)
