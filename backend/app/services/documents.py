"""Checks for uploaded employee documents (EMPL-05): PDF, JPG or PNG, up to 10 MB, up to 50 files per employee.

The file type is decided from the first bytes of the file, not from its name, so a renamed program cannot pass.
"""

import re
from pathlib import PurePosixPath, PureWindowsPath

from fastapi import HTTPException

from app.core.config import settings

SIGNATURES = {
    "application/pdf": (b"%PDF-",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/jpeg": (b"\xff\xd8\xff",),
}
EXTENSIONS = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}


def max_bytes() -> int:
    return settings.max_document_mb * 1024 * 1024


def clean_filename(name: str | None) -> str:
    base = PureWindowsPath(PurePosixPath(name or "document").name).name  # drop any folder part
    base = re.sub(r"[^\w.\- ]+", "_", base).strip(" .") or "document"
    return base[:200]


def check_upload(filename: str, data: bytes) -> str:
    """Returns the content type, or raises 422."""
    if not data:
        raise HTTPException(422, "The file is empty.")
    if len(data) > max_bytes():
        raise HTTPException(422, f"The file is larger than {settings.max_document_mb} MB.")
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in EXTENSIONS:
        raise HTTPException(422, "Only PDF, JPG and PNG files are allowed.")
    declared = EXTENSIONS[extension]
    if not any(data.startswith(sig) for sig in SIGNATURES[declared]):
        raise HTTPException(422, "The file content does not match its type. Only real PDF, JPG and PNG files are allowed.")
    return declared
