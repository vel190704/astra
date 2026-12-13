"""Content-addressed, immutable blob store (ADR-006): ``<root>/<sha256[:2]>/<sha256>``.

A blob is written once, read-only (0444), and never overwritten: the final name is created with
``os.link`` from a temporary file in the same directory, which fails if the name exists, so a
second upload of the same bytes is a no-op (free deduplication). Types are detected from the
file's leading bytes, never from its name or the client's Content-Type.
"""

import hashlib
import io
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

READ_ONLY = 0o444
MAX_UPLOAD_BYTES = 50 * 1024 * 1024

# ISO-BMFF brands of HEIF still images (ISO/IEC 23008-12), as phones write them.
_HEIF_BRANDS = {b"heic", b"heix", b"heim", b"heis", b"hevc", b"hevx", b"mif1", b"msf1"}


class UnsupportedMediaError(ValueError):
    """The bytes are not a type the journal accepts."""


@dataclass(frozen=True)
class StoredBlob:
    sha256: str
    size_bytes: int
    path: Path  # absolute
    created: bool  # False if identical bytes were already stored


def sniff_mime(data: bytes) -> str | None:
    """MIME type from magic bytes: JPEG, PNG or HEIC/HEIF; ``None`` for anything else."""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if len(data) >= 12 and data[4:8] == b"ftyp" and data[8:12] in _HEIF_BRANDS:
        return "image/heic"
    return None


def blob_path(root: Path, sha256: str) -> Path:
    if len(sha256) != 64 or any(c not in "0123456789abcdef" for c in sha256):
        raise ValueError("not a lowercase hex SHA-256")
    return root / sha256[:2] / sha256


def put(root: Path, data: bytes) -> StoredBlob:
    """Store ``data`` under its SHA-256; existing blobs are left untouched."""
    sha = hashlib.sha256(data).hexdigest()
    final = blob_path(root, sha)
    if final.exists():
        return StoredBlob(sha, len(data), final, created=False)
    final.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=final.parent, prefix=".incoming-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, READ_ONLY)
        try:
            os.link(tmp, final)  # atomic, and refuses to replace an existing name
            created = True
        except FileExistsError:  # a concurrent writer stored the same bytes first
            created = False
    finally:
        os.unlink(tmp)
    return StoredBlob(sha, len(data), final, created=created)


def heic_to_jpeg(data: bytes, quality: int = 90) -> bytes:
    """A JPEG display copy of a HEIC/HEIF image (browsers cannot show HEIC).

    Decoded with pillow-heif (libheif + libde265), converted to 8-bit RGB and written by Pillow
    with the original EXIF block, so capture time and orientation survive. The copy is for
    display only; the HEIC original stays the stored record.
    """
    import pillow_heif
    from PIL import Image

    pillow_heif.register_heif_opener()
    with Image.open(io.BytesIO(data)) as img:
        exif = img.info.get("exif")
        out = io.BytesIO()
        rgb = img.convert("RGB")
        if exif:
            rgb.save(out, "JPEG", quality=quality, exif=exif)
        else:
            rgb.save(out, "JPEG", quality=quality)
    return out.getvalue()
