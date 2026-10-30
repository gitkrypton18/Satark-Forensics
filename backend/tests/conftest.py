import pytest

from app.api.deps import current_user
from app.core import ratelimit
from app.main import app
from app.services import auth_service

TEST_USER = {"username": "tester", "role": "admin", "token_version": 0, "disabled": False}


@pytest.fixture(autouse=True)
def _isolate(monkeypatch):
    ratelimit.reset()
    auth_service.reset_for_tests()
    monkeypatch.setattr("app.core.config.settings.preload_models", False)
    # Route tests run as a signed-in administrator; test_auth.py removes this override.
    app.dependency_overrides[current_user] = lambda: TEST_USER
    yield
    app.dependency_overrides.pop(current_user, None)
    ratelimit.reset()
