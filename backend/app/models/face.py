"""Part 3.1: face codes and one-time liveness challenges.

Only the 128-number face code is kept, encrypted. No photo or video is stored.
"""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.timeutil import utcnow
from app.models.mixins import Timestamps, UUIDPk


class FaceProfile(UUIDPk, Timestamps, Base):
    __tablename__ = "face_profiles"

    employee_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("employees.id", ondelete="CASCADE"), unique=True, index=True)
    encoding_encrypted: Mapped[str] = mapped_column(Text, nullable=False)  # Fernet-encrypted JSON list of 128 numbers
    samples: Mapped[int] = mapped_column(Integer, nullable=False, default=1)  # camera frames averaged into the code
    enrolled_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))


class FaceChallenge(UUIDPk, Base):
    """A liveness challenge ("blink", "turn your head left") that can be used once and expires fast."""

    __tablename__ = "face_challenges"

    employee_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("employees.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)
