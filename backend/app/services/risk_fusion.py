"""Deterministic risk fusion over an existing ml/src pipeline result.

Rules only: no weights are fitted and no probability is produced. Model outputs,
rules/indicators, reputation and extraction/language uncertainty stay separate
signals. There is deliberately no "safe" level; absence of signals yields
"insufficient_evidence".
"""
from typing import Any

BASIS = "deterministic_rules_v1"


POSITIVE_LABEL = {"message": "scam", "transcript": "scam", "email": "unwanted"}
NON_THREAT_INTENTS = {"Legitimate / Benign", "General Spam / Telemarketing"}
SOCIAL_TEXT = {
    "urgency": "Urgency language",
    "fear": "Fear/threat language",
    "authority_impersonation": "Authority impersonation language",
    "reward_bait": "Reward/prize bait language",
    "financial_pressure": "Financial pressure language",
}
CREDENTIAL_INTENTS = {"OTP / Credential Theft", "Fake KYC", "Bank Account Freeze"}

ALWAYS_LIMITATIONS = (
    "Scores are uncalibrated research-model outputs, not probabilities of fraud.",
    "Live webpage, DNS, TLS and redirect behaviour were not inspected.",
    "No reputation-feed match is not evidence of safety; feed freshness is unknown.",
    "A benign model label is not a safety verdict; this is a research assessment requiring human review.",
)


def _top(component: dict) -> tuple[str, float]:
    prediction = component["predictions"][0]
    label = str(prediction["label"])
    return label, float(prediction["scores"].get(label, 0.0))


def _signal(code: str, source: str, text: str, strength: str, family: str = "text", **evidence: Any) -> dict:
    # family = evidence basis. Message/intent/social heads all read the same text,
    # so they are one family and do not corroborate each other.
    return {"code": code, "source": source, "text": text, "strength": strength, "family": family,
            "evidence": evidence}


def _collect(result: dict) -> list[dict]:
    signals: list[dict] = []
    components = result.get("components", {})
    kind = result.get("kind")

    listed = [r for r in result.get("reputation", {}).get("results", []) if r.get("status") == "listed_in_snapshot"]
    for hit in listed:
        signals.append(_signal("reputation_listed", "reputation",
                               "URL appears in the OpenPhish snapshot", "strong", family="reputation", url=hit.get("url")))

    if kind in POSITIVE_LABEL and kind in components:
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
        flagged = [p for p in urls["predictions"] if p["label"] == "phishing"]
        if flagged:
            signals.append(_signal("url_model_phishing", "model",
                                   "URL has phishing-like lexical patterns", "moderate",
                                   family="url",
                                   flagged=len(flagged), total=urls.get("count", len(urls["predictions"]))))
    return signals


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
    if result.get("kind") == "email":
        limitations.append("Email header authentication (SPF/DKIM/DMARC) was not verified.")
    return limitations


def fuse(result: dict) -> dict:
    signals = _collect(result)
    level = _level(signals)
    reasons = [s["text"] for s in signals]
    if not reasons:
        reasons = ["No risk signals were produced by the available components; this is not evidence of safety."]
    return {
        "risk_level": level,
        "assessment_status": "research_assessment_review_required",
        "basis": BASIS,
        "calibrated": False,
        "reasons": reasons,
        "signals": signals,
        "limitations": _limitations(result, signals),
    }
