import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, LargeBinary, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.timeutil import utcnow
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
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime)  # the last time frames were analysed (CAMR-03)
    last_fps: Mapped[float | None] = mapped_column(Float)  # frames analysed per second, from the AI heartbeat
    low_fps_since: Mapped[datetime | None] = mapped_column(DateTime)  # start of a run of heartbeats below half the expected rate
    status_changed_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_test_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_test_message: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    snapshot_requested_at: Mapped[datetime | None] = mapped_column(DateTime)  # the Super Admin asked for one picture to draw zones on

    zones: Mapped[list["Zone"]] = relationship(back_populates="camera", cascade="all, delete-orphan", order_by="Zone.name")


class CameraSnapshot(UUIDPk, Timestamps, Base):
    """One still picture per camera, only so the Super Admin can draw zones on it. Taken on request, deleted after 24 hours."""

    __tablename__ = "camera_snapshots"

    camera_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("cameras.id", ondelete="CASCADE"), unique=True, nullable=False)
    image: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)  # JPEG
    taken_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)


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


class CameraStatusChange(UUIDPk, Base):
    """CAMR-03: history of a camera's health (used later for the camera-offline alert and suggestion rule 10)."""

    __tablename__ = "camera_status_changes"

    camera_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("cameras.id", ondelete="CASCADE"), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    previous_status: Mapped[str | None] = mapped_column(String(20))
    changed_at: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False)


class CameraViewLog(UUIDPk, Base):
    """CAMR-07: every live view of a camera, with who watched and for how long."""

    __tablename__ = "camera_view_logs"

    camera_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("cameras.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False, default=utcnow)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime)
    ip_address: Mapped[str | None] = mapped_column(String(64))

    camera: Mapped[Camera] = relationship(lazy="joined")
    user: Mapped["User | None"] = relationship(lazy="joined")  # noqa: F821


class ZoneCount(UUIDPk, Base):
    """ATND-06: people entering and leaving through an Entry/Exit zone in a period. Nobody is identified."""

    __tablename__ = "zone_counts"
    __table_args__ = (Index("ix_zone_counts_branch_time", "branch_id", "captured_at"),)

    zone_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("zones.id", ondelete="CASCADE"), index=True, nullable=False)
    camera_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("cameras.id", ondelete="CASCADE"), nullable=False)
    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("branches.id", ondelete="CASCADE"), nullable=False)
    entered: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    exited: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    captured_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
