import pytest

from app.core import ratelimit


@pytest.fixture(autouse=True)
def _isolate(monkeypatch):
    ratelimit.reset()
    monkeypatch.setattr("app.core.config.settings.preload_models", False)
    yield
    ratelimit.reset()
