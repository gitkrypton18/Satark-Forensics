import pytest

from app.api.deps import current_user
from app.core import ratelimit
from app.main import app
from app.services import audit_store, auth_service, result_cache

TEST_USER = {"username": "tester", "role": "admin", "token_version": 0, "disabled": False}


@pytest.fixture(autouse=True)
def audit_events(monkeypatch):
    """Capture audit entries instead of writing to a database. Tests may request this by name."""
    events: list[tuple] = []
    monkeypatch.setattr(audit_store, "record",
                        lambda actor, action, detail=None, ip=None: events.append((actor, action, detail or {})))
    return events


@pytest.fixture(autouse=True)
def _isolate(monkeypatch):
    ratelimit.reset()
    result_cache.clear()
    auth_service.reset_for_tests()
    # Real password hashing is deliberately slow (see test_auth.py::test_production_hashing_cost_is_not_weakened),
    # which would dominate the suite. Hashes record their own iteration count, so this stays correct.
    monkeypatch.setattr(auth_service, "_ITERATIONS", 1_000)
    # Route tests have no database: an empty queue unless a test says otherwise.
    from app.services import job_store
    monkeypatch.setattr(job_store, "queue_depth", lambda: {})
    monkeypatch.setattr("app.core.config.settings.preload_models", False)
    # Route tests run as a signed-in administrator; test_auth.py removes this override.
    app.dependency_overrides[current_user] = lambda: TEST_USER
    yield
    app.dependency_overrides.pop(current_user, None)
    ratelimit.reset()
