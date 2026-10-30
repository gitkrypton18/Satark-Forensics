from pathlib import Path

from fastapi.testclient import TestClient

from app.core import ratelimit
from app.core.config import settings
from app.main import app
from app.services import ml_service

client = TestClient(app)


def test_rejects_wrong_extension():
    r = client.post("/api/v1/analyze", files={"file": ("evil.joblib", b"pickle")})
    assert r.status_code == 415


def test_rejects_content_extension_mismatch():
    r = client.post("/api/v1/analyze", files={"file": ("fake.png", b"not a png at all")})
    assert r.status_code == 415


def test_rejects_oversized_file(monkeypatch):
    monkeypatch.setattr(settings, "max_upload_bytes", 1000)
    r = client.post("/api/v1/analyze", files={"file": ("big.png", b"\x89PNG\r\n\x1a\n" + b"0" * 2000)})
    assert r.status_code == 413


def test_rejects_oversized_text(monkeypatch):
    monkeypatch.setattr(settings, "max_text_chars", 10)
    assert client.post("/api/v1/analyze", json={"kind": "message", "text": "x" * 11}).status_code == 413


def test_request_cannot_override_model_or_resource_path(monkeypatch):
    seen = []
    monkeypatch.setattr(ml_service, "run_analysis", lambda r: seen.append(r) or {"kind": "message"})
    for field in ("resource_root", "model_path", "registry", "bundle", "path", "executor"):
        r = client.post("/api/v1/analyze", json={"kind": "message", "text": "x", field: "C:/evil/model.joblib"})
        assert r.status_code == 422, field
    assert seen == []
    # multipart form fields are ignored; only server-built args reach the pipeline
    r = client.post("/api/v1/analyze", files={"file": ("a.eml", b"From: a\nSubject: s\n\nb\n")},
                    data={"resource_root": "C:/evil", "path": "C:/evil/x.joblib"})
    assert r.status_code == 200
    assert set(seen[0]) == {"kind", "path"} and "evil" not in seen[0]["path"]


def test_resource_root_comes_only_from_config(monkeypatch, tmp_path):
    captured = {}
    monkeypatch.setattr(settings, "ml_resources_dir", tmp_path)

    class Stub:
        @staticmethod
        def analyze_input(request, root, executor=None, extractor=None):
            captured["root"] = Path(root)
            return {"kind": request["kind"]}

    monkeypatch.setattr(ml_service, "_pipeline", lambda: (Stub, None))
    monkeypatch.setattr(ml_service, "get_executor", lambda: object())
    ml_service.run_analysis({"kind": "message", "text": "x"})
    assert captured["root"] == tmp_path.resolve()


def test_rate_limit(monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_requests", 3)
    monkeypatch.setattr(ml_service, "run_analysis", lambda r: {"kind": "message"})
    ratelimit.reset()
    codes = [client.post("/api/v1/analyze", json={"kind": "message", "text": "x"}).status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]


def test_cors_restricted_to_frontend_origin():
    ok = client.options("/api/v1/analyze", headers={"Origin": settings.frontend_origin,
        "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"})
    bad = client.options("/api/v1/analyze", headers={"Origin": "http://evil.example",
        "Access-Control-Request-Method": "POST"})
    assert ok.headers.get("access-control-allow-origin") == settings.frontend_origin
    assert "access-control-allow-origin" not in bad.headers


def test_no_hardcoded_db_password_in_config():
    source = Path(__file__).parents[1].joinpath("app/core/config.py").read_text()
    assert "sfic_dev_password" not in source
