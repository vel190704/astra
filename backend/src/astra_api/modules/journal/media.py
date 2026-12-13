"""Observation photos: stored as immutable blobs (ADR-006) and linked to an observation.

Every image the journal accepts in M4 (phone JPEG/HEIC, PNG) is lossy or non-linear, so its
blob is ``display_only``: never offered to photometry (PLAN.md; FITS arrives with M6). A HEIC
upload is kept as the original (role raw) and gets a JPEG display copy, stored as its own blob
that points back to the original (``derived_from_sha256``).
"""

import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from astra_api.core import storage
from astra_api.core.errors import ConflictError, DomainError, NotFoundError
from astra_api.modules.journal.models import Blob, Observation, ObservationMedia


class UnsupportedMediaTypeError(DomainError):
    status = 415
    type_slug = "unsupported-media-type"


class PayloadTooLargeError(DomainError):
    status = 413
    type_slug = "payload-too-large"


def _blob_row(
    session: Session,
    stored: storage.StoredBlob,
    root: Path,
    mime: str,
    filename: str | None,
    derived_from: str | None,
) -> Blob:
    row = session.get(Blob, stored.sha256)
    if row is None:  # identical bytes uploaded before keep their first row
        row = Blob(
            sha256=stored.sha256,
            size_bytes=stored.size_bytes,
            mime=mime,
            original_filename=filename,
            storage_path=str(stored.path.relative_to(root)),
            display_only=True,
            derived_from_sha256=derived_from,
        )
        session.add(row)
        session.flush()
    return row


def add_media(
    session: Session,
    root: Path,
    o: Observation,
    data: bytes,
    filename: str | None,
    caption: str,
) -> None:
    if len(data) > storage.MAX_UPLOAD_BYTES:
        raise PayloadTooLargeError(f"files are limited to {storage.MAX_UPLOAD_BYTES} bytes")
    mime = storage.sniff_mime(data)
    if mime is None:
        raise UnsupportedMediaTypeError("only JPEG, PNG and HEIC/HEIF images are accepted")
    raw = storage.put(root, data)
    linked = session.scalar(
        select(ObservationMedia).where(
            ObservationMedia.observation_id == o.id, ObservationMedia.blob_sha256 == raw.sha256
        )
    )
    if linked is not None:
        raise ConflictError("this file is already attached to the observation")
    _blob_row(session, raw, root, mime, filename, None)
    session.add(
        ObservationMedia(observation_id=o.id, blob_sha256=raw.sha256, role="raw", caption=caption)
    )
    if mime == "image/heic":
        try:
            jpeg = storage.heic_to_jpeg(data)
        except Exception as exc:  # decoder errors come in several types
            raise UnsupportedMediaTypeError(f"could not decode the HEIC image: {exc}") from exc
        display = storage.put(root, jpeg)
        name = f"{Path(filename).stem}.jpg" if filename else None
        _blob_row(session, display, root, "image/jpeg", name, raw.sha256)
        session.add(
            ObservationMedia(
                observation_id=o.id, blob_sha256=display.sha256, role="display", caption=caption
            )
        )
    session.flush()


def remove_media(session: Session, o: Observation, media_id: uuid.UUID) -> None:
    """Unlink a photo (and its display copy) from the observation. Blobs are never deleted."""
    m = session.get(ObservationMedia, media_id)
    if m is None or m.observation_id != o.id:
        raise NotFoundError(f"media {media_id} not found on observation {o.id}")
    copies = session.scalars(
        select(ObservationMedia)
        .join(Blob, Blob.sha256 == ObservationMedia.blob_sha256)
        .where(ObservationMedia.observation_id == o.id, Blob.derived_from_sha256 == m.blob_sha256)
    )
    for c in copies:
        session.delete(c)
    session.delete(m)
    session.flush()


def blob_file(session: Session, root: Path, sha256: str) -> tuple[Path, Blob]:
    try:
        path = storage.blob_path(root, sha256)
    except ValueError as exc:
        raise NotFoundError("not a blob id") from exc
    row = session.get(Blob, sha256)
    if row is None or not path.exists():
        raise NotFoundError(f"blob {sha256} not found")
    return path, row
