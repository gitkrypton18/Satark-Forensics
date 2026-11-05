"""Single finalization path shared by the synchronous and background endpoints."""
from app.services import ml_service, risk_fusion, text_normalizer

ASSESSMENT_STATUS = "research_assessment_review_required"
NOTICE = (
    "Research assessment only. A model label such as 'benign' or the absence of a "
    "reputation-feed match is not evidence that content is safe; verdict is "
    "'unknown / insufficient evidence' unless a human reviewer decides otherwise."
)
# Kinds whose text is free prose or a link, where hidden characters and defanged links are meaningful. Raw email
# files and uploads are left untouched so evidence is analysed as received.
NORMALISED_KINDS = {"message", "url", "transcript"}


def run(request: dict) -> dict:
    flags: list[str] = []
    if request.get("kind") in NORMALISED_KINDS and isinstance(request.get("text"), str):
        text, flags = text_normalizer.normalise(request["text"])
        request = {**request, "text": text}
    result = ml_service.run_analysis(request)
    result["normalisation"] = flags
    result["risk_assessment"] = risk_fusion.fuse(result)
    result["assessment_status"] = ASSESSMENT_STATUS
    result["verdict"] = "unknown_insufficient_evidence"
    result["safety_notice"] = NOTICE
    result["engine"] = {"fusion": risk_fusion.VERSION, "rules": "lexicon_rules_v1", "url_insights": "url_insights_v2"}
    return result
