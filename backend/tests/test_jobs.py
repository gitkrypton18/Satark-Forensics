import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services import analysis_service, job_runner, job_store
from app.services.ml_service import MLUnavailable

client = TestClient(app)
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


@pytest.fixture
def store(monkeypatch):
    """In-memory stand-in for the job store so route tests need no database."""
    calls = {"created": [], "submitted": []}
    monkeypatch.setattr(job_store, "ensure_schema", lambda: None)

    def create(payload, key=None, owner=None):
        calls["created"].append((payload, key))
        return calls.setdefault("id", uuid4()), key != "repeat"

    monkeypatch.setattr(job_store, "create", create)
    monkeypatch.setattr(job_store, "get", lambda identifier: {"status": "running"})
    monkeypatch.setattr(job_runner, "submit", lambda identifier, payload: calls["submitted"].append((identifier, payload)))
    return calls


def test_text_job_is_queued_without_running_in_request(store):
    response = client.post("/api/v1/jobs", json={"kind": "message", "text": "hello"})
    assert response.status_code == 202
    assert response.json() == {"id": str(store["id"]), "status": "queued",
                               "status_url": f"/api/v1/jobs/{store['id']}"}
    assert store["created"] == [({"kind": "message", "text": "hello"}, None)]
    assert store["submitted"] == [(store["id"], {"kind": "message", "text": "hello"})]


def test_repeated_idempotency_key_does_not_dispatch_twice(store):
    response = client.post("/api/v1/jobs", json={"kind": "message", "text": "hello"},
                           headers={"Idempotency-Key": "repeat"})
    assert response.status_code == 202
    assert response.json()["status"] == "running"  # the original job's state
    assert store["submitted"] == []


def test_job_rejects_model_path_override(store):
    r = client.post("/api/v1/jobs", json={"kind": "message", "text": "x", "resource_root": "C:/attacker"})
    assert r.status_code == 422 and store["created"] == []


def test_file_job_persists_original_and_passes_only_server_path(store, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    r = client.post("/api/v1/jobs", files={"file": ("../../evil name.png", PNG)})
    assert r.status_code == 202
    payload = store["created"][0][0]
    assert set(payload) == {"kind", "path"} and payload["kind"] == "image"
    saved = Path(payload["path"])
    assert saved.parent == tmp_path and saved.read_bytes() == PNG
    assert "evil" not in saved.name  # content-addressed, client name never used


@pytest.mark.parametrize("name,data,code", [("a.joblib", b"x", 415), ("a.png", b"not png", 415)])
def test_file_job_rejects_bad_uploads(store, name, data, code):
    assert client.post("/api/v1/jobs", files={"file": (name, data)}).status_code == code
    assert store["created"] == []


def test_declared_oversize_body_is_rejected_before_parsing(store):
    r = client.post("/api/v1/jobs", content=b"x", headers={
        "Content-Type": "multipart/form-data; boundary=x", "Content-Length": str(500 * 1024 * 1024)})
    assert r.status_code == 413


def test_job_status_does_not_expose_original_request(monkeypatch):
    job_id, now = uuid4(), datetime.now(timezone.utc)
    monkeypatch.setattr(job_store, "get", lambda identifier: {
        "id": job_id, "owner": "tester", "status": "succeeded", "request": {"text": "secret", "path": "C:/x"},
        "result": {"assessment_status": "research_assessment_review_required"},
        "error": None, "attempts": 1, "created_at": now, "updated_at": now,
        "started_at": now, "finished_at": now})
    body = client.get(f"/api/v1/jobs/{job_id}").json()
    assert body["status"] == "succeeded" and "request" not in body


def test_unknown_job_is_404(monkeypatch):
    monkeypatch.setattr(job_store, "get", lambda identifier: None)
    assert client.get(f"/api/v1/jobs/{uuid4()}").status_code == 404


# --- runner behaviour -------------------------------------------------------

@pytest.fixture
def runner(monkeypatch):
    log = []
    monkeypatch.setattr(job_store, "claim", lambda i: log.append("claim") or True)
    monkeypatch.setattr(job_store, "succeed", lambda i, r: log.append(("succeed", r)))
    monkeypatch.setattr(job_store, "fail", lambda i, e: log.append(("fail", e)))
    monkeypatch.setattr(job_store, "retry_or_fail", lambda i, e: log.append(("retry", e)) or "queued")
    monkeypatch.setattr(job_runner, "submit", lambda i, r: log.append("resubmit"))
    return log


def test_runner_success(monkeypatch, runner):
    monkeypatch.setattr(analysis_service, "run", lambda r: {"ok": True})
    job_runner._run(uuid4(), {"kind": "message", "text": "x"})
    assert runner == ["claim", ("succeed", {"ok": True})]


def test_runner_retries_transient_failure(monkeypatch, runner):
    def boom(_):
        raise MLUnavailable("registry")

    monkeypatch.setattr(analysis_service, "run", boom)
    job_runner._run(uuid4(), {})
    assert runner == ["claim", ("retry", "MLUnavailable"), "resubmit"]


def test_runner_fails_bad_input_without_retry(monkeypatch, runner):
    def boom(_):
        raise ValueError("bad input with /private/path")

    monkeypatch.setattr(analysis_service, "run", boom)
    job_runner._run(uuid4(), {})
    assert runner == ["claim", ("fail", "ValueError")]  # type only, no message


def test_runner_skips_job_it_cannot_claim(monkeypatch, runner):
    monkeypatch.setattr(job_store, "claim", lambda i: False)
    monkeypatch.setattr(analysis_service, "run", lambda r: pytest.fail("must not run"))
    job_runner._run(uuid4(), {})
    assert runner == []


# --- bounded queue ------------------------------------------------------------

@pytest.fixture
def bounded(monkeypatch):
    """Real submit/_refill with a fake executor, so nothing runs and no database is touched."""
    handed = []
    monkeypatch.setattr(job_runner._executor, "submit", lambda fn, *a: handed.append(a[0]))
    monkeypatch.setattr(settings, "job_max_queue", 2)
    monkeypatch.setattr(job_runner, "_inflight", set())
    monkeypatch.setattr(job_runner, "_deferred", False)
    return handed


def test_submit_stops_at_the_in_memory_limit_and_keeps_the_rest_in_the_database(bounded):
    ids = [uuid4() for _ in range(3)]
    assert [job_runner.submit(i, {}) for i in ids] == [True, True, False]
    assert bounded == ids[:2]
    assert job_runner._deferred is True


def test_submitting_the_same_job_twice_does_not_double_dispatch(bounded):
    job_id = uuid4()
    assert job_runner.submit(job_id, {}) and job_runner.submit(job_id, {})
    assert bounded == [job_id]


def test_finished_job_frees_a_slot_and_pulls_the_next_waiting_job(bounded, monkeypatch):
    first, second, waiting = uuid4(), uuid4(), uuid4()
    job_runner.submit(first, {})
    job_runner.submit(second, {})
    job_runner.submit(waiting, {})                     # does not fit: stays queued in the database
    asked = []
    monkeypatch.setattr(job_store, "queued", lambda limit, exclude: asked.append((limit, set(exclude))) or [{"id": waiting, "request": {}}])
    monkeypatch.setattr(job_store, "claim", lambda i: False)
    job_runner._run(first, {})
    assert asked == [(1, {second})]
    assert bounded == [first, second, waiting]
    assert job_runner._deferred is True                # it filled the slot exactly, so the next completion checks again


def test_a_refill_error_never_kills_the_worker(bounded, monkeypatch):
    first = uuid4()
    job_runner.submit(first, {})
    job_runner.submit(uuid4(), {})
    job_runner.submit(uuid4(), {})
    monkeypatch.setattr(job_store, "queued", lambda *_: (_ for _ in ()).throw(RuntimeError("db down")))
    monkeypatch.setattr(job_store, "claim", lambda i: False)
    job_runner._run(first, {})                          # must not raise
    assert job_runner._deferred is True                 # tried again on the next completion


def test_has_room_refuses_when_the_backlog_is_full_and_fails_open_on_store_errors(monkeypatch):
    monkeypatch.setattr(settings, "job_max_backlog", 10)
    monkeypatch.setattr(job_store, "queue_depth", lambda: {"queued": 7, "running": 2})
    assert job_runner.has_room(1) is True
    assert job_runner.has_room(2) is False
    monkeypatch.setattr(job_store, "queue_depth", lambda: (_ for _ in ()).throw(RuntimeError("db down")))
    assert job_runner.has_room(5) is True


def test_a_full_queue_is_refused_with_503_before_anything_is_stored(store, monkeypatch):
    monkeypatch.setattr(job_runner, "has_room", lambda n=1: False)
    response = client.post("/api/v1/jobs", json={"kind": "message", "text": "hello"})
    assert response.status_code == 503 and response.headers["retry-after"] == "60"
    assert store["submitted"] == []


# --- real PostgreSQL (opt-in) ------------------------------------------------

TEST_DB = os.environ.get("SFIC_TEST_DATABASE_URL")


@pytest.mark.skipif(not TEST_DB, reason="set SFIC_TEST_DATABASE_URL to run against PostgreSQL")
def test_store_lifecycle_against_postgres(monkeypatch):
    monkeypatch.setattr(settings, "database_url", TEST_DB)
    monkeypatch.setattr(settings, "job_max_attempts", 2)
    job_store.reset_for_tests()
    job_store.ensure_schema()
    key = f"test-{uuid4()}"
    ana, ben = f"ana-{uuid4().hex[:8]}", f"ben-{uuid4().hex[:8]}"
    job_id, created = job_store.create({"kind": "message", "text": "x"}, key, ana)
    again, created_again = job_store.create({"kind": "message", "text": "other"}, key, ana)
    assert created and not created_again and again == job_id  # idempotent
    other, created_other = job_store.create({"kind": "message", "text": "x"}, key, ben)
    assert created_other and other != job_id  # keys are scoped per owner
    assert [j["id"] for j in job_store.list_jobs(ana)] == [job_id]

    assert job_store.claim(job_id) and not job_store.claim(job_id)  # exactly one claimant
    assert job_store.retry_or_fail(job_id, "RuntimeError") == "queued"  # attempt 1 of 2
    assert job_store.claim(job_id)
    assert job_store.retry_or_fail(job_id, "RuntimeError") == "failed"  # attempts exhausted
    assert job_store.get(job_id)["status"] == "failed"

    crashed, _ = job_store.create({"kind": "message", "text": "y"}, f"test-{uuid4()}")
    assert job_store.claim(crashed)  # simulate a crash while running
    assert crashed in [item["id"] for item in job_store.recover()]  # requeued on restart
    assert job_store.claim(crashed)
    job_store.succeed(crashed, {"ok": True})
    row = job_store.get(crashed)
    assert row["status"] == "succeeded" and row["result"] == {"ok": True} and row["error"] is None
    from app.core.database import connect
    with connect() as connection:  # leave the shared test database clean
        connection.execute("DELETE FROM analysis_jobs WHERE owner = ANY(%s) OR id = %s", ([ana, ben], crashed))


def test_network_checks_flag_is_passed_only_when_the_user_opts_in(store):
    assert client.post("/api/v1/jobs", json={"kind": "url", "text": "http://a.example/", "network_checks": True}).status_code == 202
    assert store["created"][-1][0] == {"kind": "url", "text": "http://a.example/", "network_checks": True}
    assert client.post("/api/v1/jobs", json={"kind": "url", "text": "http://a.example/", "network_checks": False}).status_code == 202
    assert "network_checks" not in store["created"][-1][0]
    assert client.post("/api/v1/jobs", json={"kind": "url", "text": "x", "network_checks": "maybe"}).status_code == 422


def test_file_job_can_opt_in_to_network_checks(store, monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    r = client.post("/api/v1/jobs", files={"file": ("a.png", PNG)}, data={"network_checks": "true"})
    assert r.status_code == 202 and store["created"][0][0]["network_checks"] is True


def test_operator_switch_is_added_server_side_and_cannot_be_sent_by_a_client(monkeypatch):
    from app.services import ml_service
    seen = []
    class Fake:
        @staticmethod
        def analyze_input(request, root, executor=None, extractor=None):
            seen.append(request); return {"kind": "url"}
    monkeypatch.setattr(ml_service, "_pipeline", lambda: (Fake, None))
    monkeypatch.setattr(ml_service, "get_executor", lambda: object())
    monkeypatch.setattr(ml_service, "_resources", lambda: Path("."))
    monkeypatch.setattr(settings, "url_checks_enabled", False)
    ml_service.run_analysis({"kind": "url", "text": "x", "url_checks_enabled": True})
    assert seen[0]["url_checks_enabled"] is False
    assert client.post("/api/v1/jobs", json={"kind": "url", "text": "x", "url_checks_enabled": True}).status_code == 422
