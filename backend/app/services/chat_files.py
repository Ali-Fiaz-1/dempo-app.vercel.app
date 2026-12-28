"""Checks for files sent in chat: pictures, PDF, Office files and plain text, up to max_chat_file_mb.

The type is decided from the first bytes of the file, not from its name. Files are always served as downloads, never opened by the server.
"""

from fastapi import HTTPException

from app.core.config import settings
from app.services import documents

ZIP = b"PK\x03\x04"
OFFICE = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}
TEXT = {"txt": "text/plain", "csv": "text/csv"}
ALLOWED_TEXT = "PDF, JPG, PNG, WEBP, DOCX, XLSX, PPTX, TXT or CSV"


def max_bytes() -> int:
    return settings.max_chat_file_mb * 1024 * 1024


def is_image(content_type: str) -> bool:
    return content_type.startswith("image/")


def check(filename: str, data: bytes) -> str:
    """Returns the content type, or raises 422."""
    if not data:
        raise HTTPException(422, "The file is empty.")
    if len(data) > max_bytes():
        raise HTTPException(422, f"The file is larger than {settings.max_chat_file_mb} MB.")
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    wrong = HTTPException(422, "The file content does not match its type.")
    if extension in documents.EXTENSIONS:
        return documents.check_upload(filename, data)
    if extension == "webp":
        if not (data[:4] == b"RIFF" and data[8:12] == b"WEBP"):
            raise wrong
        return "image/webp"
    if extension in OFFICE:
        if not data.startswith(ZIP):
            raise wrong
        return OFFICE[extension]
    if extension in TEXT:
        if b"\x00" in data:
            raise wrong
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            raise wrong from None
        return TEXT[extension]
    raise HTTPException(422, f"Only {ALLOWED_TEXT} files can be sent.")
