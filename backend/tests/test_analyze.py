import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import ml_service

client = TestClient(app)
FAKE = {"schema_version": "1.0", "kind": "message", "review_required": False, "warnings": [],
        "components": {"message": {"predictions": [{"label": "benign", "scores": {"benign": 0.9}}]}}}
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
PDF = b"%PDF-1.4\n" + b"0" * 64
EML = b"From: a@example.com\nSubject: hi\n\nbody text\n"
WAV = b"RIFF\x00\x00\x00\x00WAVE" + b"0" * 64
MP3 = b"ID3\x03\x00" + b"0" * 64


@pytest.fixture
def calls(monkeypatch):
    seen = []

    def fake(request):
        seen.append(dict(request))
        if "path" in request:
            assert Path(request["path"]).is_file()
        return {**FAKE, "kind": request["kind"]}

    monkeypatch.setattr(ml_service, "run_analysis", fake)
    return seen


@pytest.mark.parametrize("kind", ["message", "url", "email", "transcript"])
def test_text_inputs(calls, kind):
    text = "http://example.test/login" if kind == "url" else "Your OTP is 123456"
    response = client.post("/api/v1/analyze", json={"kind": kind, "text": text})
    assert response.status_code == 200
    body = response.json()
    assert body["assessment_status"] == "research_assessment_review_required"
    assert body["verdict"] == "unknown_insufficient_evidence"
    assert body["review_required"] is False  # pipeline value preserved as-is
    assert body["risk_assessment"]["risk_level"] == "insufficient_evidence"  # benign label != safe
    assert body["risk_assessment"]["limitations"]
    assert body["components"]["message"]["predictions"][0]["label"] == "benign"
    assert calls == [{"kind": kind, "text": text}]


@pytest.mark.parametrize("name,data,kind", [
    ("shot.png", PNG, "image"), ("shot.jpg", b"\xff\xd8\xff\xe0" + b"0" * 32, "image"),
    ("doc.pdf", PDF, "pdf"), ("mail.eml", EML, "email_file"),
    ("call.wav", WAV, "audio"), ("call.mp3", MP3, "audio"),
])
def test_file_inputs(calls, name, data, kind):
    response = client.post("/api/v1/analyze", files={"file": (name, data)})
    assert response.status_code == 200
    assert response.json()["assessment_status"] == "research_assessment_review_required"
    assert calls[0]["kind"] == kind
    assert set(calls[0]) == {"kind", "path"}
    assert not Path(calls[0]["path"]).exists()  # temp file removed


def test_ml_unavailable_is_503(monkeypatch):
    def boom(_):
        raise ml_service.MLUnavailable("not configured")

    monkeypatch.setattr(ml_service, "run_analysis", boom)
    assert client.post("/api/v1/analyze", json={"kind": "message", "text": "x"}).status_code == 503


RESOURCES = Path(os.environ.get("SATARK_RESOURCE_ROOT", r"F:\HACKHATHONS\Resources"))


@pytest.mark.skipif(not (RESOURCES / "trained_models" / "deployment_selection.json").is_file(),
                    reason="trusted model resources not present")
def test_real_pipeline_text_and_url(monkeypatch):
    monkeypatch.setattr("app.core.config.settings.ml_resources_dir", RESOURCES)
    ml_service.reset_for_tests()
    response = client.post("/api/v1/analyze", json={"kind": "message",
        "text": "Dear customer your KYC expires today, update at http://sbi-kyc-update.example.xyz/login"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["assessment_status"] == "research_assessment_review_required"
    assert body["probabilities_calibrated"] is False
    assert "message" in body["components"] and "urls" in body["components"]
    assert "language_identification" in body
