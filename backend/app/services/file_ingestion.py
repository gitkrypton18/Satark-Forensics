"""Upload validation and server-controlled temporary storage."""
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from app.core.config import settings

# extension -> (analysis kind, magic-byte check)
_ALLOWED = {
    ".png": ("image", lambda b: b.startswith(b"\x89PNG\r\n\x1a\n")),
    ".jpg": ("image", lambda b: b.startswith(b"\xff\xd8\xff")),
    ".jpeg": ("image", lambda b: b.startswith(b"\xff\xd8\xff")),
    ".pdf": ("pdf", lambda b: b.startswith(b"%PDF-")),
    ".eml": ("email_file", lambda b: b"\n" in b[:100_000] and b"\x00" not in b[:4096]),
    ".wav": ("audio", lambda b: b[:4] == b"RIFF" and b[8:12] == b"WAVE"),
    ".mp3": ("audio", lambda b: b.startswith(b"ID3") or (len(b) > 1 and b[0] == 0xFF and b[1] & 0xE0 == 0xE0)),
}


class UploadRejected(ValueError):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def classify_upload(filename: str | None, head: bytes) -> str:
    suffix = Path(filename or "").suffix.lower()
    if suffix not in _ALLOWED:
        raise UploadRejected("Unsupported file type; allowed: " + ", ".join(sorted(_ALLOWED)), 415)
    kind, check = _ALLOWED[suffix]
    if not head or not check(head):
        raise UploadRejected("File content does not match its extension", 415)
    return kind


@contextmanager
def stored_upload(filename: str | None, data: bytes):
    """Validate, write to a server-chosen temp path (client filename only
    contributes a vetted suffix), and always delete afterward."""
    kind = classify_upload(filename, data[:100_000])
    limit = settings.max_audio_upload_bytes if kind == "audio" else settings.max_upload_bytes
    if len(data) > limit:
        raise UploadRejected(f"File exceeds {limit} byte limit", 413)
    suffix = Path(filename).suffix.lower()
    descriptor, name = tempfile.mkstemp(prefix="satark_upload_", suffix=suffix)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
        yield kind, name
    finally:
        try:
            os.unlink(name)
        except OSError:
            pass


async def read_limited(upload, kind_hint_name: str | None) -> bytes:
    """Read at most the largest allowed size + 1 so oversize is detected without buffering unboundedly."""
    cap = max(settings.max_upload_bytes, settings.max_audio_upload_bytes) + 1
    data = await upload.read(cap)
    return data
