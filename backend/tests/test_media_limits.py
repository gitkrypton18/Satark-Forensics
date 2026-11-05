import asyncio
import struct
import threading

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services import analysis_service, media_limits
from app.services.file_ingestion import UploadRejected, validate_upload

client = TestClient(app)


def png(width, height):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", width, height) + b"\x08\x02\x00\x00\x00" + b"0" * 20


def jpeg(width, height):
    sof = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, height, width, 1) + b"\x01\x11\x00"
    return b"\xff\xd8\xff\xe0" + struct.pack(">H", 4) + b"AB" + sof + b"0" * 20


def wav(seconds, rate=16000):
    byte_rate = rate * 2
    fmt = b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, byte_rate, 2, 16)
    size = int(seconds * byte_rate)
    return b"RIFF" + struct.pack("<I", 36 + size) + b"WAVE" + fmt + b"data" + struct.pack("<I", size) + b"\0" * 64


def test_a_small_image_file_declaring_a_huge_canvas_is_refused_before_decoding():
    for data, name in ((png(20000, 20000), "a.png"), (jpeg(20000, 20000), "a.jpg")):
        with pytest.raises(UploadRejected) as error:
            validate_upload(name, data)
        assert error.value.status == 413 and "megapixels" in str(error.value)
    assert validate_upload("ok.png", png(1200, 800)) == ("image", ".png")
    assert validate_upload("ok.jpg", jpeg(1200, 800)) == ("image", ".jpg")


def test_unreadable_image_headers_are_left_to_the_decoder():
    assert validate_upload("odd.png", b"\x89PNG\r\n\x1a\n" + b"0" * 64) == ("image", ".png")


def test_pdf_page_budget_counts_page_objects_and_declared_counts():
    many = b"%PDF-1.7\n" + b"".join(b"<< /Type /Page /Parent 1 0 R >>\n" for _ in range(60))
    declared = b"%PDF-1.7\n<< /Type /Pages /Count 5000 /Kids [] >>\n"
    for data in (many, declared):
        with pytest.raises(UploadRejected) as error:
            validate_upload("a.pdf", data)
        assert "pages" in str(error.value)
    few = b"%PDF-1.7\n<< /Type /Pages /Count 2 >>\n<< /Type /Page >>\n<< /Type /Page >>\n"
    assert validate_upload("a.pdf", few) == ("pdf", ".pdf")


def test_audio_duration_budget_for_wav_and_mp3():
    with pytest.raises(UploadRejected) as error:
        validate_upload("long.wav", wav(3 * 3600))
    assert "minutes" in str(error.value)
    assert validate_upload("short.wav", wav(30)) == ("audio", ".wav")
    # 128 kbps MPEG-1 Layer III frame header, then ~5 MB of data (about 5.2 minutes) is fine, 12 MB (12.5 min) is not.
    frame = bytes([0xFF, 0xFB, 0x90, 0x00])
    assert validate_upload("ok.mp3", frame + b"\0" * 5_000_000) == ("audio", ".mp3")
    with pytest.raises(UploadRejected):
        validate_upload("long.mp3", frame + b"\0" * 12_000_000)


def test_pool_runs_work_and_refuses_when_running_plus_waiting_is_full(monkeypatch):
    monkeypatch.setattr(settings, "max_concurrent_media", 1)
    monkeypatch.setattr(settings, "media_queue", 1)
    media_limits.reset_for_tests()
    release = threading.Event()

    async def scenario():
        first = asyncio.create_task(media_limits.run_bounded(release.wait, 5, timeout=5))
        second = asyncio.create_task(media_limits.run_bounded(lambda: "second", timeout=5))
        await asyncio.sleep(0.2)
        with pytest.raises(media_limits.MediaBusy):
            await media_limits.run_bounded(lambda: "third", timeout=5)
        release.set()
        assert await first is True and await second == "second"
        assert await media_limits.run_bounded(lambda: "again", timeout=5) == "again"   # slots came back

    asyncio.run(scenario())
    media_limits.reset_for_tests()


def test_work_that_outlives_its_caller_keeps_its_slot_until_it_ends(monkeypatch):
    monkeypatch.setattr(settings, "max_concurrent_media", 1)
    monkeypatch.setattr(settings, "media_queue", 0)
    media_limits.reset_for_tests()
    release = threading.Event()

    async def scenario():
        with pytest.raises(asyncio.TimeoutError):
            await media_limits.run_bounded(release.wait, 5, timeout=0.2)
        with pytest.raises(media_limits.MediaBusy):          # the timed-out job is still running
            await media_limits.run_bounded(lambda: 1, timeout=1)
        release.set()
        await asyncio.sleep(0.2)
        assert await media_limits.run_bounded(lambda: 2, timeout=1) == 2

    asyncio.run(scenario())
    media_limits.reset_for_tests()


def test_public_upload_over_budget_is_413_and_a_busy_pool_is_503(monkeypatch):
    big = client.post("/api/v1/public/check", files={"file": ("a.png", png(20000, 20000))})
    assert big.status_code == 413
    monkeypatch.setattr(analysis_service, "run", lambda r: {"kind": r["kind"], "risk_assessment": {"risk_level": "insufficient_evidence", "reasons": [], "limitations": []}})

    async def busy(*a, **k):
        raise media_limits.MediaBusy("Several files are being checked right now. Please try again in a minute.")

    monkeypatch.setattr(media_limits, "run_bounded", busy)
    response = client.post("/api/v1/public/check", files={"file": ("a.png", png(100, 100))})
    assert response.status_code == 503 and response.headers["retry-after"] == "30"
