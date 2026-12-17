"""Profile photos: check the image, keep it in the database, give back its address.

The app shrinks the picture to 256 px before it sends it; the server still checks what it receives (type by its first bytes, size),
because nothing from a client is trusted. The address is unguessable (a random id), is the same until the photo is replaced, and
the browser may keep the image for a long time.
"""

import base64
import binascii
import re
import uuid

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models import Photo

MAX_BYTES = 300 * 1024
PATH_PREFIX = "/api/v1/photos/"
_PATH = re.compile(r"^/api/v1/photos/([0-9a-f-]{36})$")
_DATA_URL = re.compile(r"^data:(image/(?:png|jpeg|webp));base64,([A-Za-z0-9+/=\s]+)$")
_MAGIC = {"image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff"}


def _bad(message: str) -> HTTPException:
    return HTTPException(422, message)


def decode(image: str) -> tuple[str, bytes]:
    """A data URL ('data:image/png;base64,...') to (content type, bytes); refuses anything that is not a small PNG, JPEG or WebP."""
    match = _DATA_URL.match(image or "")
    if not match:
        raise _bad("Send the photo as a PNG, JPG or WebP image.")
    content_type = match.group(1)
    try:
        data = base64.b64decode(match.group(2), validate=False)
    except (binascii.Error, ValueError) as exc:
        raise _bad("The photo could not be read.") from exc
    if len(data) > MAX_BYTES:
        raise _bad("The photo is larger than 300 KB. Use a smaller picture.")
    ok = data.startswith(_MAGIC[content_type]) if content_type in _MAGIC else data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if not ok:
        raise _bad("The file is not really that kind of image.")
    return content_type, data


def store(db: Session, image: str, old_url: str | None = None) -> str:
    """Save the new photo, remove the one it replaces, return the address to keep on the user or employee."""
    content_type, data = decode(image)
    photo = Photo(content_type=content_type, size_bytes=len(data), content=data)
    db.add(photo)
    db.flush()
    discard(db, old_url)
    return PATH_PREFIX + str(photo.id)


def discard(db: Session, url: str | None) -> None:
    """Delete the stored image behind an address of ours. Other addresses (the demo photos) are left alone."""
    match = _PATH.match(url or "")
    if match:
        photo = db.get(Photo, uuid.UUID(match.group(1)))
        if photo:
            db.delete(photo)
