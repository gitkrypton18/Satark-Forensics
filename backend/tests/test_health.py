from fastapi.testclient import TestClient

from app.api.routes import health
from app.main import app

client = TestClient(app)


def test_liveness() -> None:
    response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ready_ok(monkeypatch) -> None:
    monkeypatch.setattr(health, "check_database", lambda: (True, "ok"))
    monkeypatch.setattr(health.ml_service, "registry_status", lambda: (True, "10 classifiers loaded"))
    r = client.get("/api/v1/health/ready")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_ready_fails_when_database_down(monkeypatch) -> None:
    monkeypatch.setattr(health, "check_database", lambda: (False, "OperationalError"))
    monkeypatch.setattr(health.ml_service, "registry_status", lambda: (True, "ok"))
    r = client.get("/api/v1/health/ready")
    assert r.status_code == 503 and r.json()["checks"]["database"]["ok"] is False


def test_ready_fails_when_registry_unloadable(monkeypatch) -> None:
    monkeypatch.setattr(health, "check_database", lambda: (True, "ok"))
    monkeypatch.setattr(health.ml_service, "registry_status", lambda: (False, "ML_RESOURCES_DIR is not configured"))
    r = client.get("/api/v1/health/ready")
    assert r.status_code == 503 and r.json()["checks"]["model_registry"]["ok"] is False
