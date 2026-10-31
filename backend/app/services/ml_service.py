"""Thin, safe adapter over the existing ml/src pipeline (src.analyze_local).

The resource root and model registry are fixed by server configuration; nothing
from a request reaches the model-loading path.
"""
import importlib
import sys
import threading
from pathlib import Path

from app.core.config import settings

_lock = threading.Lock()
_executor = None
_semaphore = threading.BoundedSemaphore(settings.max_concurrent_analyses)


class MLUnavailable(RuntimeError):
    pass


def _resources() -> Path:
    if settings.ml_resources_dir is None:
        raise MLUnavailable("ML_RESOURCES_DIR is not configured")
    return Path(settings.ml_resources_dir).resolve(strict=True)


def _pipeline():
    source = str(Path(settings.ml_source_dir).resolve(strict=True))
    if source not in sys.path:
        sys.path.insert(0, source)
    return importlib.import_module("src.analyze_local"), importlib.import_module("src.pipeline")


def get_executor():
    global _executor
    with _lock:
        if _executor is None:
            try:
                _, pipeline = _pipeline()
                registry = _resources() / "trained_models" / "deployment_selection.json"
                _executor = pipeline.CachedExecutor(registry)
            except MLUnavailable:
                raise
            except Exception as error:
                raise MLUnavailable(f"model registry failed to load: {type(error).__name__}") from error
        return _executor


def registry_status() -> tuple[bool, str]:
    try:
        executor = get_executor()
    except (MLUnavailable, OSError) as error:
        return False, str(error)
    return True, f"{len(executor.entries)} classifiers loaded"


def run_analysis(request: dict) -> dict:
    """request is built by the route from whitelisted fields only."""
    analyze_local, _ = _pipeline()
    executor = get_executor()
    if not _semaphore.acquire(timeout=30):
        raise MLUnavailable("analysis capacity exhausted")
    try:
        # The operator switch is added here, server-side; a request can never set it.
        request = {**request, "url_checks_enabled": settings.url_checks_enabled}
        return analyze_local.analyze_input(request, _resources(), executor=executor)
    finally:
        _semaphore.release()


def reset_for_tests() -> None:
    global _executor
    _executor = None
