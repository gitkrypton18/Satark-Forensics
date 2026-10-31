from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services import job_store

client = TestClient(app)
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


@pytest.fixture
def uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "upload_dir", tmp_path)
    return tmp_path


def job_with(path, kind="image", owner="tester"):
    now = datetime.now(timezone.utc)
    return {"id": uuid4(), "owner": owner, "status": "succeeded", "request": {"kind": kind, "path": str(path)},
            "result": {"ok": 1}, "error": None, "attempts": 1, "created_at": now, "updated_at": now,
            "started_at": now, "finished_at": now}


def serve(monkeypatch, job):
    monkeypatch.setattr(job_store, "get", lambda identifier: job)
    return f"/api/v1/jobs/{job['id']}/evidence"


def test_image_evidence_is_previewed_inline_with_safe_headers(uploads, monkeypatch, audit_events):
    file = uploads / ("a" * 64 + ".png")
    file.write_bytes(PNG)
    response = client.get(serve(monkeypatch, job_with(file)))
    assert response.status_code == 200 and response.content == PNG
    assert response.headers["content-type"] == "image/png"
    assert response.headers["content-disposition"].startswith("inline")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "sandbox" in response.headers["content-security-policy"]
    assert response.headers["cache-control"] == "private, no-store"
    assert ("tester", "evidence.view") in [(actor, action) for actor, action, _ in audit_events]


@pytest.mark.parametrize("suffix,content_type", [(".pdf", "application/pdf"), (".eml", "message/rfc822")])
def test_documents_are_downloads_not_inline(uploads, monkeypatch, suffix, content_type):
    file = uploads / ("b" * 64 + suffix)
    file.write_bytes(b"%PDF-1.4\n" if suffix == ".pdf" else b"From: a\n\nbody\n")
    response = client.get(serve(monkeypatch, job_with(file, kind="pdf")))
    assert response.headers["content-type"].startswith(content_type)
    assert response.headers["content-disposition"].startswith("attachment")


def test_other_investigators_cannot_read_someone_elses_evidence(uploads, monkeypatch):
    from app.api.deps import current_user
    file = uploads / ("c" * 64 + ".png")
    file.write_bytes(PNG)
    url = serve(monkeypatch, job_with(file, owner="ana"))
    app.dependency_overrides[current_user] = lambda: {"username": "ben", "role": "analyst", "token_version": 0, "disabled": False}
    assert client.get(url).status_code == 404
    app.dependency_overrides[current_user] = lambda: {"username": "boss", "role": "admin", "token_version": 0, "disabled": False}
    assert client.get(url).status_code == 200


def test_a_path_outside_the_evidence_directory_is_never_served(uploads, monkeypatch, tmp_path_factory):
    outside = tmp_path_factory.mktemp("elsewhere") / "secret.png"
    outside.write_bytes(PNG)
    assert client.get(serve(monkeypatch, job_with(outside))).status_code == 404
    traversal = uploads / ".." / outside.parent.name / "secret.png"
    assert client.get(serve(monkeypatch, job_with(traversal))).status_code == 404


def test_text_jobs_and_unsupported_types_have_no_evidence(uploads, monkeypatch):
    text_job = job_with("")
    text_job["request"] = {"kind": "message", "text": "hello"}
    assert client.get(serve(monkeypatch, text_job)).status_code == 404
    odd = uploads / ("d" * 64 + ".exe")
    odd.write_bytes(b"MZ")
    assert client.get(serve(monkeypatch, job_with(odd))).status_code == 404


def test_missing_file_is_a_404_not_a_crash(uploads, monkeypatch):
    assert client.get(serve(monkeypatch, job_with(uploads / ("e" * 64 + ".png")))).status_code == 404


def test_job_details_describe_evidence_without_leaking_the_server_path(uploads, monkeypatch):
    file = uploads / ("f" * 64 + ".png")
    file.write_bytes(PNG)
    job = job_with(file)
    monkeypatch.setattr(job_store, "get", lambda identifier: job)
    body = client.get(f"/api/v1/jobs/{job['id']}").json()
    assert body["evidence"] == {"kind": "image", "url": f"/api/v1/jobs/{job['id']}/evidence"}
    assert str(uploads) not in str(body) and "request" not in body
