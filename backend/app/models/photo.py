"""Profile photos (AUTH-06, EMPL-02): the small image itself. Users and employees keep only its address, /api/v1/photos/<id>."""

from datetime import datetime

from sqlalchemy import DateTime, Integer, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.timeutil import utcnow
from app.models.mixins import UUIDPk


class Photo(UUIDPk, Base):
    __tablename__ = "photos"

    content_type: Mapped[str] = mapped_column(String(30), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False, deferred=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
