"""Deterministic risk fusion over an existing ml/src pipeline result.

Rules only: no weights are fitted and no probability is produced. Model outputs,
rules/indicators, reputation and extraction/language uncertainty stay separate
signals. There is deliberately no "safe" level; absence of signals yields
"insufficient_evidence".
"""
import ipaddress
from typing import Any
from urllib.parse import urlsplit

from app.services import trusted_domains, url_insights

BASIS = "deterministic_rules_v2"
VERSION = "risk_fusion_v3"


POSITIVE_LABEL = {"message": "scam", "transcript": "scam", "email": "unwanted"}
NON_THREAT_INTENTS = {"Legitimate / Benign", "General Spam / Telemarketing"}
SOCIAL_TEXT = {
    "urgency": "Urgency language",
    "fear": "Fear/threat language",
    "authority_impersonation": "Authority impersonation language",
    "reward_bait": "Reward/prize bait language",
    "financial_pressure": "Financial pressure language",
}

# Email header findings that matter, with the strength each earns. All are claims read from the message.
HEADER_FLAGS = {
    "display_name_address_mismatch": ("moderate", "Sender display name shows a different address than the real one"),
    "reply_to_differs": ("weak", "Replies are directed to a different domain than the sender"),
    "return_path_differs": ("weak", "Envelope sender domain differs from the visible sender"),
    "dkim_domain_not_aligned": ("weak", "DKIM signature is not for the sender's domain"),
    "spf_fail_claimed": ("weak", "A header claims SPF failed"),
    "dkim_fail_claimed": ("weak", "A header claims DKIM failed"),
    "dmarc_fail_claimed": ("weak", "A header claims DMARC failed"),
    "dkim_verification_failed": ("weak", "The DKIM signature did not verify against the signer's published key"),
    "missing_from": ("weak", "The sender address is missing or malformed"),
}
NETWORK_FLAGS = {
    "certificate_invalid": ("moderate", "The site's TLS certificate did not validate"),
    "certificate_expired": ("weak", "The site's TLS certificate has expired"),
    "certificate_issued_in_last_14_days": ("weak", "The site's TLS certificate was issued in the last 14 days"),
    "redirects_to_a_different_domain": ("weak", "The link redirects to a different domain"),
    "no_https": ("weak", "The link does not use HTTPS"),
    "too_many_redirects": ("weak", "The link redirects more than five times"),
}
# Message-reading models are meaningless when the only text is a decoded QR payload.
TEXT_MODEL_SOURCES_IGNORED = {"qr_only"}

ALWAYS_LIMITATIONS = (
    "Scores are uncalibrated research-model outputs, not probabilities of fraud.",
    "No reputation-feed match is not evidence of safety; feed freshness is unknown.",
    "A benign model label is not a safety verdict; this is a research assessment requiring human review.",
)


def _transcript_model_unusable(result: dict) -> bool:
    # External test (2026-10-31): the transcript model flagged 299-300 of 300 legitimate Gujarati,
    # Hindi, Bengali, Assamese, Kannada and Malayalam call texts as scams, so outside English its
    # label carries no information.
    if result.get("kind") != "transcript":
        return False
    predictions = (result.get("language_identification") or {}).get("predictions") or [{}]
    language = predictions[0].get("language")
    return bool(language) and language != "en"


def _top(component: dict) -> tuple[str, float]:
    prediction = component["predictions"][0]
    label = str(prediction["label"])
    return label, float(prediction["scores"].get(label, 0.0))


def _signal(code: str, source: str, text: str, strength: str, family: str = "text", **evidence: Any) -> dict:
    # family = evidence basis. Message/intent/social heads all read the same text,
    # so they are one family and do not corroborate each other.
    return {"code": code, "source": source, "text": text, "strength": strength, "family": family,
            "evidence": evidence}


def _url_structure(result: dict) -> list[dict]:
    """Offline checks on the URL text itself. Weak: plenty of legitimate links look odd."""
    signals, seen = [], set()
    urls = [i.get("normalized", "") for i in result.get("observed_indicators", []) if i.get("type") == "url"]
    for url in urls[:50]:
        try:
            parts = urlsplit(url)
            host = parts.hostname or ""
        except ValueError:
            continue
        found = []
        try:
            ipaddress.ip_address(host)
            found.append(("url_ip_host", "A link uses a raw IP address instead of a domain name"))
        except ValueError:
            pass
        if "xn--" in host:
            found.append(("url_punycode_host", "A link's domain uses punycode (possible look-alike characters)"))
        if parts.username or parts.password:
            found.append(("url_embedded_credentials", "A link contains a username or password part, a common disguise"))
        for code, text in found:
            if code not in seen:
                seen.add(code)
                signals.append(_signal(code, "rules", text, "weak", family="url", url=url))
    return signals


def _header_signals(result: dict) -> list[dict]:
    headers = (result.get("media") or {}).get("headers") or {}
    out = []
    for flag in headers.get("flags", []):
        rule = HEADER_FLAGS.get(flag["code"])
        if rule:
            out.append(_signal(f"header_{flag['code']}", "email_headers", rule[1], rule[0], family="headers", detail=flag["detail"]))
    return out


def _qr_signals(result: dict) -> list[dict]:
    out = []
    for item in result.get("observed_indicators", []):
        if item.get("type") == "qr_upi_payment":
            out.append(_signal("qr_upi_payment_request", "qr", "A QR code requests a UPI payment", "weak",
                               family="payment", payee=item.get("value")))
    return out


def _network_signals(result: dict) -> list[dict]:
    out = []
    for check in (result.get("network_checks") or {}).get("results", []):
        if check.get("status") != "ok":
            continue
        for flag in check.get("flags", []):
            rule = NETWORK_FLAGS.get(flag)
            if rule:
                out.append(_signal(f"network_{flag}", "network", rule[1], rule[0], family="network", url=check.get("url")))
    return out


def _domain_signals(result: dict) -> list[dict]:
    """Imitation of known names, shorteners, free hosting, risky endings: from url_insights, one signal per kind."""
    out, seen = [], set()
    for url in _observed_urls(result)[:10]:
        for code, strength, text in url_insights.analyse(url)["signals"]:
            if code not in seen:
                seen.add(code)
                out.append(_signal(code, "rules", text, strength, family="domain", url=url))
    return out


def _input_signals(result: dict) -> list[dict]:
    flags = result.get("normalisation") or []
    out = []
    if "hidden_characters" in flags:
        out.append(_signal("input_hidden_characters", "rules", "The text contains invisible characters, a trick used to slip past filters", "weak", family="input"))
    if "defanged_link" in flags or "spaced_scheme" in flags:
        out.append(_signal("input_obfuscated_link", "rules", "A link is written in a disguised form (for example hxxp or [.])", "weak", family="input"))
    return out


def _collect(result: dict) -> list[dict]:
    signals: list[dict] = _input_signals(result) + (_url_structure(result) + _domain_signals(result) + _header_signals(result)
                           + _qr_signals(result) + _network_signals(result))
    components = result.get("components", {})
    kind = result.get("kind")
    if (result.get("media") or {}).get("text_source") in TEXT_MODEL_SOURCES_IGNORED:
        components = {key: value for key, value in components.items() if key == "urls"}

    listed = [r for r in result.get("reputation", {}).get("results", []) if r.get("status") == "listed_in_snapshot"]
    for hit in listed:
        signals.append(_signal("reputation_listed", "reputation",
                               "URL appears in the OpenPhish snapshot", "strong", family="reputation", url=hit.get("url")))

    if (result.get("media") or {}).get("text_source") not in TEXT_MODEL_SOURCES_IGNORED:
        # Fixed language-independent rules (see ml/src/lexicon_rules.py): their own evidence family, so a rule hit
        # plus a model label corroborate each other, while several rules together stay a single line of evidence.
        for rule in result.get("rule_signals") or []:
            signals.append(_signal(rule["code"], "rule", rule["text"], "moderate", family="rules", matched=rule.get("matched")))

    if kind in POSITIVE_LABEL and kind in components and not _transcript_model_unusable(result):
        label, score = _top(components[kind])
        if label == POSITIVE_LABEL[kind]:
            text = {"message": "Message classifier predicts scam",
                    "transcript": "Transcript classifier predicts scam",
                    "email": "Email classifier predicts unwanted (spam/phishing mixture)"}[kind]
            signals.append(_signal(f"{kind}_model_positive", "model", text,
                                   "weak" if kind == "email" else "moderate", label=label, score=score))
        elif label == "spam":
            signals.append(_signal("spam_label", "model", "Message classifier predicts general spam", "weak",
                                   label=label, score=score))

    if "intent" in components:
        label, score = _top(components["intent"])
        if label not in NON_THREAT_INTENTS:
            signals.append(_signal("scam_intent", "model", f"Predicted scam intent: {label}", "moderate",
                                   label=label, score=score))

    for name, text in SOCIAL_TEXT.items():
        component = components.get("social_engineering", {}).get(name)
        if component and _top(component)[0] == "1":
            signals.append(_signal(f"social_{name}", "model", text + " detected", "weak",
                                   score=_top(component)[1]))

    urls = components.get("urls")
    if urls:
        flagged = _untrusted_flagged(result, urls)
        if flagged:
            signals.append(_signal("url_model_phishing", "model",
                                   "URL has phishing-like lexical patterns", "moderate",
                                   family="url",
                                   flagged=len(flagged), total=urls.get("count", len(urls["predictions"]))))
    if _is_plain_otp_notice(result):
        # A genuine "your OTP is 123456, do not share it" text is the classifiers' best-known false alarm. With no link,
        # no phone number to call and no rule hit, the text-model signals are kept but only as weak evidence.
        for signal in signals:
            if signal["source"] == "model" and signal["family"] == "text" and signal["strength"] == "moderate":
                signal["strength"] = "weak"
    elif _only_official_links(result) and not any(s["source"] in ("rule", "rules") for s in signals):
        # A delivery or bank notice whose only link is the owner's own site is the intent head's other familiar false
        # alarm. Without a rule hit or a link oddity, its text-model signals are kept but only as weak evidence.
        for signal in signals:
            if signal["source"] == "model" and signal["family"] == "text" and signal["strength"] == "moderate":
                signal["strength"] = "weak"
    return signals


def _only_official_links(result: dict) -> bool:
    urls = _observed_urls(result)
    return bool(urls) and all(trusted_domains.is_trusted(u) for u in urls)


def _observed_urls(result: dict) -> list[str]:
    return [i.get("normalized") or i.get("value") or "" for i in result.get("observed_indicators", []) if i.get("type") == "url"]


def _untrusted_flagged(result: dict, urls: dict) -> list[dict]:
    """URL-model positives, minus links to hosts only their owner can control (see trusted_domains)."""
    predictions = urls["predictions"]
    observed = _observed_urls(result)
    flagged = [(index, p) for index, p in enumerate(predictions) if p["label"] == "phishing"]
    if not observed:
        return [p for _, p in flagged]
    if len(observed) == len(predictions):
        return [p for index, p in flagged if not trusted_domains.is_trusted(observed[index])]
    # Alignment unknown: only drop the signal when every link in the message is trusted.
    return [] if all(trusted_domains.is_trusted(u) for u in observed) else [p for _, p in flagged]


def _trusted_links_noted(result: dict) -> bool:
    observed = _observed_urls(result)
    return any(trusted_domains.is_trusted(u) for u in observed)


def _is_plain_otp_notice(result: dict) -> bool:
    if "otp_notice" not in (result.get("rule_notices") or []) or result.get("rule_signals"):
        return False
    hooks = {"url", "phone", "email", "upi_handle", "qr_upi_payment"}
    return not any(i.get("type") in hooks for i in result.get("observed_indicators", []))


def _level(signals: list[dict]) -> str:
    strengths = [s["strength"] for s in signals]
    moderate_families = {s["family"] for s in signals if s["strength"] == "moderate"}
    # High needs a feed listing or moderate signals from two independent
    # evidence families (e.g. text model + URL model). Agreement between heads
    # reading the same text is not corroboration.
    if "strong" in strengths or len(moderate_families) >= 2:
        return "high"
    if moderate_families:
        return "medium"
    if "weak" in strengths:
        return "low"
    return "insufficient_evidence"


def _limitations(result: dict, signals: list[dict]) -> list[str]:
    limitations = list(ALWAYS_LIMITATIONS)
    media = result.get("media")
    if media:
        method = media.get("method", "extraction")
        limitations.append(f"Text came from {method}; extraction errors (e.g. misread URLs) can change the result.")
        if media.get("truncated_text") or media.get("truncated_pages"):
            limitations.append("Extracted content was truncated; part of the evidence was not analysed.")
    languages = result.get("language_identification", {})
    if languages.get("status") == "failed":
        limitations.append("Language identification failed.")
    if any("Language is uncertain" in w for w in result.get("warnings", [])):
        limitations.append("Language is uncertain or outside validated English/Hindi coverage.")
    if any(s["code"] == "scam_intent" and s["evidence"].get("label") == "OTP / Credential Theft" for s in signals):
        limitations.append("OTP detection has known false positives on legitimate OTP/bank messages; verify the sender.")
    if _trusted_links_noted(result):
        limitations.append("Links to well-known official domains (for example government, bank or large-platform sites) were not scored by the link model. That says nothing about the message around them: a scam can still point to a real site, so judge the request itself.")
    if _is_plain_otp_notice(result):
        limitations.append("This reads like a standard one-time-password notice (it tells you not to share the code), so the model alerts were reduced to weak evidence. Only use the code yourself, and never read it out to anyone who contacts you.")
    if _transcript_model_unusable(result):
        limitations.append("The call-transcript model was not used: it is only usable on English text and flags nearly every non-English transcript as a scam. Rely on the other evidence and on human review.")
    if result.get("kind") == "email":
        limitations.append("Email header authentication (SPF/DKIM/DMARC) was not verified; values shown are claims inside the message.")
    if (media or {}).get("text_source") == "qr_only":
        limitations.append("No readable text was found besides a QR code; message-text models were not used.")
    network = result.get("network_checks") or {}
    if any(r.get("status") == "ok" for r in network.get("results", [])):
        limitations.append("A header-only network check was made for some links at one moment; page content was not inspected.")
    else:
        limitations.append("Live webpage, DNS, TLS and redirect behaviour were not inspected.")
    return limitations


def fuse(result: dict) -> dict:
    signals = _collect(result)
    level = _level(signals)
    # strongest evidence first, so a notification or popup that shows only one line shows the one that matters
    rank = {"strong": 0, "moderate": 1, "weak": 2}
    reasons = [s["text"] for s in sorted(signals, key=lambda s: rank.get(s["strength"], 3))]
    if not reasons:
        reasons = ["No risk signals were produced by the available components; this is not evidence of safety."]
    base = {"high": 80, "medium": 50, "low": 20, "insufficient_evidence": 0}[level]
    score = min(base + 4 * sum(1 for x in signals if x["strength"] != "weak") + len(signals), base + (19 if level != "high" else 20))
    actions = {
        "high": "Do not open, reply, pay or share any code. Report it to 1930 or cybercrime.gov.in; if money moved, call your bank now.",
        "medium": "Do not act on this yet. Contact the sender through their official app or website, not through this message.",
        "low": "Only minor signs were found. Stay careful with links and with any request for money or codes.",
        "insufficient_evidence": "No strong warning was found, which is not a guarantee. Never share an OTP or PIN.",
    }
    return {
        "risk_level": level,
        "score": score,
        "recommended_action": actions[level],
        "engine_version": VERSION,
        "assessment_status": "research_assessment_review_required",
        "basis": BASIS,
        "calibrated": False,
        "reasons": reasons,
        "signals": signals,
        "limitations": _limitations(result, signals),
    }
