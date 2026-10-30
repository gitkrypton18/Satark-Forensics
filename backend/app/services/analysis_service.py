"""Single finalization path shared by the synchronous and background endpoints."""
from app.services import ml_service, risk_fusion

ASSESSMENT_STATUS = "research_assessment_review_required"
NOTICE = (
    "Research assessment only. A model label such as 'benign' or the absence of a "
    "reputation-feed match is not evidence that content is safe; verdict is "
    "'unknown / insufficient evidence' unless a human reviewer decides otherwise."
)


def run(request: dict) -> dict:
    result = ml_service.run_analysis(request)
    result["risk_assessment"] = risk_fusion.fuse(result)
    result["assessment_status"] = ASSESSMENT_STATUS
    result["verdict"] = "unknown_insufficient_evidence"
    result["safety_notice"] = NOTICE
    return result
