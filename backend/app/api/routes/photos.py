"""Profile photos (AUTH-06, EMPL-02). The image is public by its random address, like the pictures in a chat app, so the browser can show it
in a plain image tag; it holds no other data."""

import uuid

from fastapi import APIRouter, HTTPException, Response, status

from app.api.deps import DbSession
from app.models import Photo

router = APIRouter(prefix="/photos", tags=["Photos"])


@router.get("/{photo_id}", summary="A profile photo", response_class=Response, responses={200: {"content": {"image/*": {}}}})
def get_photo(photo_id: uuid.UUID, db: DbSession) -> Response:
    photo = db.get(Photo, photo_id)
    if photo is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such photo.")
    return Response(
        content=photo.content,
        media_type=photo.content_type,
        headers={"Cache-Control": "public, max-age=86400, immutable", "X-Content-Type-Options": "nosniff"},
    )
