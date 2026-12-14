import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.timeutil import utcnow
from app.models.mixins import UUIDPk


class PostureEvent(UUIDPk, Base):
    """POST-06: a result from the AI service. No image or video is ever stored (POST-07)."""

    __tablename__ = "posture_events"
    __table_args__ = (Index("ix_posture_events_employee_time", "employee_id", "captured_at"),)

    employee_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("employees.id", ondelete="SET NULL"))
    camera_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("cameras.id", ondelete="CASCADE"), index=True, nullable=False)
    zone_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("zones.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(10), nullable=False, default="change")  # change | minute
    posture: Mapped[str] = mapped_column(String(10), nullable=False)  # good | bad | uncertain
    activity: Mapped[str | None] = mapped_column(String(10))  # working | idle | inactive | absent
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    torso_lean_deg: Mapped[float | None] = mapped_column(Float)
    neck_forward_ratio: Mapped[float | None] = mapped_column(Float)
    reasons: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    captured_at: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
