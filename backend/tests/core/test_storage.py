"""Blob store: content addressing, immutability, deduplication, type sniffing, HEIC copy."""

import hashlib
import io
import stat
from pathlib import Path

import pillow_heif
import pytest
from PIL import Image

from astra_api.core import storage


def _jpeg() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (4, 3), (200, 10, 10)).save(out, "JPEG")
    return out.getvalue()


def _heic() -> bytes:
    out = io.BytesIO()
    pillow_heif.from_pillow(Image.new("RGB", (64, 48), (10, 200, 10))).save(out, quality=80)
    return out.getvalue()


def test_put_is_content_addressed_read_only_and_deduplicated(tmp_path: Path) -> None:
    data = b"\xff\xd8\xff some jpeg bytes"
    sha = hashlib.sha256(data).hexdigest()
    first = storage.put(tmp_path, data)
    assert first.sha256 == sha
    assert first.created
    assert first.path == tmp_path / sha[:2] / sha
    assert first.path.read_bytes() == data
    assert stat.S_IMODE(first.path.stat().st_mode) == 0o444
    again = storage.put(tmp_path, data)
    assert again.path == first.path
    assert not again.created
    assert [p.name for p in (tmp_path / sha[:2]).iterdir()] == [sha]  # no temp files left


def test_put_never_overwrites_an_existing_blob(tmp_path: Path) -> None:
    data = b"original"
    path = storage.blob_path(tmp_path, hashlib.sha256(data).hexdigest())
    path.parent.mkdir(parents=True)
    path.write_bytes(b"tampered")  # simulate a damaged store: put must not repair by overwrite
    assert not storage.put(tmp_path, data).created
    assert path.read_bytes() == b"tampered"


def test_blob_path_rejects_anything_but_a_sha256(tmp_path: Path) -> None:
    for bad in ["../etc/passwd", "A" * 64, "0" * 63]:
        with pytest.raises(ValueError, match="SHA-256"):
            storage.blob_path(tmp_path, bad)


def test_sniff_by_magic_bytes() -> None:
    assert storage.sniff_mime(_jpeg()) == "image/jpeg"
    assert storage.sniff_mime(b"\x89PNG\r\n\x1a\n....") == "image/png"
    assert storage.sniff_mime(_heic()) == "image/heic"
    assert storage.sniff_mime(b"SIMPLE  =                    T") is None  # FITS: not in M4
    assert storage.sniff_mime(b"GIF89a") is None


def test_heic_display_copy_is_a_jpeg_of_the_same_size() -> None:
    jpeg = storage.heic_to_jpeg(_heic())
    assert storage.sniff_mime(jpeg) == "image/jpeg"
    with Image.open(io.BytesIO(jpeg)) as img:
        assert img.size == (64, 48)
        r, g, b = img.getpixel((32, 24))  # type: ignore[misc]
        assert g > 150
        assert max(r, b) < 60
