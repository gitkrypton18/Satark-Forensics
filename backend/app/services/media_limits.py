"""Cost limits for images, PDFs and audio, and the small resident pool that runs them.

File size alone does not bound the work: a few kilobytes of PNG can declare a gigapixel canvas, a small PDF can
list thousands of pages, and a low-bitrate recording can run for hours. Each kind is therefore checked against a
budget read from the file's own header BEFORE any decoder, OCR or transcription runs. The readings are cheap
estimates: a file whose header cannot be read is passed on and the decoder rejects it if it is not valid.

Media analysis then runs on its own fixed threads, so a burst of uploads queues behind a few slots and is told to
retry, rather than occupying every worker or growing an unbounded backlog of threads.
"""
from __future__ import annotations

import asyncio
import re
import struct
import threading
from concurrent.futures import ThreadPoolExecutor

from app.core.config import settings


class MediaTooCostly(ValueError):
    """The file is within the size limit but over a pixel, page or duration budget."""


class MediaBusy(RuntimeError):
    """All media slots are in use; the caller should ask the client to retry."""


# --- budgets read from the file's own header ---------------------------------------------------------------

def _png_size(data: bytes) -> tuple[int, int] | None:
    if len(data) >= 24 and data[12:16] == b"IHDR":
        return struct.unpack(">II", data[16:24])
    return None


def _jpeg_size(data: bytes) -> tuple[int, int] | None:
    i, n = 2, len(data)
    while i + 9 < n:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker == 0xFF:
            i += 1
            continue
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):      # start-of-frame
            height, width = struct.unpack(">HH", data[i + 5:i + 9])
            return width, height
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
    return None


def image_pixels(data: bytes) -> int | None:
    size = _png_size(data) if data.startswith(b"\x89PNG") else _jpeg_size(data)
    return size[0] * size[1] if size else None


_PAGE_OBJECT = re.compile(rb"/Type\s*/Page(?![s\w])")
_PAGE_COUNT = re.compile(rb"/Count\s+(\d{1,7})")


def pdf_pages(data: bytes) -> int:
    """The larger of the page objects visible in the file and the largest /Count a page tree declares."""
    declared = max((int(m) for m in _PAGE_COUNT.findall(data)), default=0)
    return max(len(_PAGE_OBJECT.findall(data)), declared)


def wav_seconds(data: bytes) -> float | None:
    if len(data) < 44 or data[:4] != b"RIFF":
        return None
    byte_rate, i = 0, 12
    while i + 8 <= len(data):
        chunk, size = data[i:i + 4], struct.unpack("<I", data[i + 4:i + 8])[0]
        if chunk == b"fmt " and i + 20 <= len(data):
            byte_rate = struct.unpack("<I", data[i + 16:i + 20])[0]
        elif chunk == b"data":
            declared = size if size != 0xFFFFFFFF else len(data) - i - 8
            return declared / byte_rate if byte_rate else None
        i += 8 + size + (size & 1)
    return None


_MP3_KBPS = {  # MPEG-1 Layer III and MPEG-2/2.5 Layer III bit-rate tables
    1: [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320],
    2: [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],
}


def mp3_seconds(data: bytes) -> float | None:
    start = 0
    if data.startswith(b"ID3") and len(data) >= 10:
        start = 10 + ((data[6] & 0x7F) << 21 | (data[7] & 0x7F) << 14 | (data[8] & 0x7F) << 7 | (data[9] & 0x7F))
    for i in range(start, min(len(data) - 4, start + 4096)):
        if data[i] == 0xFF and data[i + 1] & 0xE0 == 0xE0:
            version, layer, index = (data[i + 1] >> 3) & 3, (data[i + 1] >> 1) & 3, data[i + 2] >> 4
            if version == 1 or layer != 1 or not 0 < index < 15:
                continue
            kbps = _MP3_KBPS[1 if version == 3 else 2][index]
            return (len(data) - i) * 8 / (kbps * 1000)
    return None


def check(kind: str, data: bytes) -> None:
    """Raise MediaTooCostly when the file's declared cost is over budget."""
    if kind == "image":
        pixels = image_pixels(data)
        if pixels is not None and pixels > settings.max_image_pixels:
            raise MediaTooCostly(f"Image is too large to check ({pixels // 1_000_000} megapixels; the limit is "
                                 f"{settings.max_image_pixels // 1_000_000}). Resize it and try again.")
    elif kind == "pdf":
        pages = pdf_pages(data)
        if pages > settings.max_pdf_pages:
            raise MediaTooCostly(f"PDF has {pages} pages; the limit is {settings.max_pdf_pages}. Send the pages that matter.")
    elif kind == "audio":
        seconds = wav_seconds(data) if data[:4] == b"RIFF" else mp3_seconds(data)
        if seconds is not None and seconds > settings.max_audio_seconds:
            raise MediaTooCostly(f"Recording is about {int(seconds // 60)} minutes; the limit is "
                                 f"{settings.max_audio_seconds // 60}. Send a shorter clip.")


# --- the resident pool -------------------------------------------------------------------------------------

_lock = threading.Lock()
_pool: ThreadPoolExecutor | None = None
_slots: threading.BoundedSemaphore | None = None


def _ensure() -> tuple[ThreadPoolExecutor, threading.BoundedSemaphore]:
    global _pool, _slots
    with _lock:
        if _pool is None:
            _pool = ThreadPoolExecutor(max_workers=settings.max_concurrent_media, thread_name_prefix="sfic-media")
            _slots = threading.BoundedSemaphore(settings.max_concurrent_media + settings.media_queue)
        return _pool, _slots


def reset_for_tests() -> None:
    global _pool, _slots
    with _lock:
        if _pool is not None:
            _pool.shutdown(wait=False)
        _pool = _slots = None


async def run_bounded(function, *args, timeout: float):
    """Run blocking media work on the resident pool. A request beyond running plus waiting capacity is refused with
    MediaBusy at once. The slot is released when the work itself ends, even if the caller stopped waiting, so
    timed-out work still counts against capacity instead of piling up behind the client's back."""
    pool, slots = _ensure()
    if not slots.acquire(blocking=False):
        raise MediaBusy("Several files are being checked right now. Please try again in a minute.")

    def work():
        try:
            return function(*args)
        finally:
            slots.release()

    try:
        future = pool.submit(work)
    except BaseException:
        slots.release()
        raise
    # A job cancelled before it started never reaches `work`, so its slot is returned here.
    future.add_done_callback(lambda done: slots.release() if done.cancelled() else None)
    return await asyncio.wait_for(asyncio.wrap_future(future), timeout)
