import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import Timestamps, UUIDPk


class Camera(UUIDPk, Timestamps, Base):
    """CAMR-01: an IP camera (RTSP address) or a simulated camera (a video file played in a loop)."""

    __tablename__ = "cameras"
    __table_args__ = (UniqueConstraint("branch_id", "name", name="uq_cameras_branch_name"),)

    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("branches.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    source_type: Mapped[str] = mapped_column(String(20), nullable=False)  # rtsp | simulated
    stream_url_encrypted: Mapped[str | None] = mapped_column(Text)  # RTSP addresses can contain a password
    simulated_source: Mapped[str | None] = mapped_column(String(255))  # video file name for simulated cameras
    frame_interval_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=1)  # CAMR-05
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="offline")  # online | degraded | offline
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_test_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_test_message: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    zones: Mapped[list["Zone"]] = relationship(back_populates="camera", cascade="all, delete-orphan", order_by="Zone.name")


class Zone(UUIDPk, Timestamps, Base):
    """CAMR-02: an area drawn on a camera view. Work-seat zones are linked to one employee (CAMR-08)."""

    __tablename__ = "zones"
    __table_args__ = (UniqueConstraint("camera_id", "name", name="uq_zones_camera_name"),)

    camera_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("cameras.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    zone_type: Mapped[str] = mapped_column(String(20), nullable=False)  # work_seat | entry_exit | restricted
    polygon: Mapped[list] = mapped_column(JSON, nullable=False)  # [[x, y], ...] as fractions (0 to 1) of the frame
    # unique: an employee has at most one seat zone at a time
    employee_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("employees.id", ondelete="SET NULL"), unique=True)

    camera: Mapped[Camera] = relationship(back_populates="zones")
    employee: Mapped["Employee | None"] = relationship(lazy="joined")  # noqa: F821
