"""Upload validation and server-controlled storage."""
import hashlib
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from fastapi import Request

from app.core.config import settings
from app.services import media_limits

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
_MULTIPART_OVERHEAD = 64 * 1024


class UploadRejected(ValueError):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def reject_oversized_request(request: Request) -> None:
    """Refuse an announced body that is too large before it is parsed or buffered."""
    declared = request.headers.get("content-length")
    if declared and declared.isdigit():
        limit = max(settings.max_upload_bytes, settings.max_audio_upload_bytes) + _MULTIPART_OVERHEAD
        if int(declared) > limit:
            raise UploadRejected(f"Request exceeds {limit} byte limit", 413)


def validate_upload(filename: str | None, data: bytes) -> tuple[str, str]:
    """Return (kind, suffix) or raise UploadRejected. Content must match the extension."""
    suffix = Path(filename or "").suffix.lower()
    if suffix not in _ALLOWED:
        raise UploadRejected("Unsupported file type; allowed: " + ", ".join(sorted(_ALLOWED)), 415)
    kind, check = _ALLOWED[suffix]
    if not data or not check(data[:100_000]):
        raise UploadRejected("File content does not match its extension", 415)
    limit = settings.max_audio_upload_bytes if kind == "audio" else settings.max_upload_bytes
    if len(data) > limit:
        raise UploadRejected(f"File exceeds {limit} byte limit", 413)
    try:
        media_limits.check(kind, data)
    except media_limits.MediaTooCostly as error:
        raise UploadRejected(str(error), 413)
    return kind, suffix


@contextmanager
def stored_upload(filename: str | None, data: bytes):
    """Synchronous path: write to a server-chosen temp file and always delete it."""
    kind, suffix = validate_upload(filename, data)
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


def save_durable(filename: str | None, data: bytes) -> tuple[str, str, str]:
    """Background path: keep the original evidence on disk, named by its SHA-256 so the
    client filename never reaches the filesystem. Returns (kind, path, sha256)."""
    kind, suffix = validate_upload(filename, data)
    digest = hashlib.sha256(data).hexdigest()
    directory = Path(settings.upload_dir)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / f"{digest}{suffix}"
    if target.exists():
        try:
            os.utime(target)    # reused: restart the grace period so a concurrent clean-up leaves it alone
        except OSError:
            pass
    else:
        descriptor, temporary = tempfile.mkstemp(dir=directory, suffix=".part")
        try:
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(data)
            os.replace(temporary, target)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
    return kind, str(target), digest


async def read_limited(upload) -> bytes:
    """Read at most the largest allowed size + 1 so an oversize file is detected."""
    cap = max(settings.max_upload_bytes, settings.max_audio_upload_bytes) + 1
    return await upload.read(cap)
