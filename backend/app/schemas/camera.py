import re
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import ORMModel

SourceType = Literal["rtsp", "simulated", "webcam"]  # "webcam" is created by the system for browser webcam mode
ZoneType = Literal["work_seat", "entry_exit", "restricted"]
SAFE_FILE = re.compile(r"^[\w][\w .\-]{0,200}\.(mp4|avi|mov|mkv)$", re.IGNORECASE)


def mask_stream_url(url: str | None) -> str | None:
    """rtsp://user:secret@host/path -> rtsp://user:***@host/path (the password never leaves the server)."""
    if not url:
        return url
    return re.sub(r"(://[^:/@\s]+):[^@/\s]*@", r"\1:***@", url)


def check_rtsp(value: str | None) -> str | None:
    if value is not None and not value.lower().startswith(("rtsp://", "rtsps://")):
        raise ValueError("The stream address must start with rtsp://")
    return value


def check_video_file(value: str | None) -> str | None:
    if value is not None and not SAFE_FILE.match(value):
        raise ValueError("Use a video file name such as office.mp4 (no folders).")
    return value


def check_polygon(points: list[list[float]] | None) -> list[list[float]] | None:
    if points is None:
        return None
    if len(points) < 3:
        raise ValueError("A zone needs at least 3 corner points.")
    for point in points:
        if len(point) != 2 or not all(0.0 <= v <= 1.0 for v in point):
            raise ValueError("Each corner point must be [x, y] with x and y between 0 and 1.")
    return points


class CameraBase(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    source_type: SourceType
    stream_url: str | None = Field(default=None, max_length=500)  # RTSP address (CAMR-01)
    simulated_source: str | None = Field(default=None, max_length=255)  # video file name, simulated cameras (CAMR-04)
    frame_interval_seconds: int = Field(default=1, ge=1, le=10)  # CAMR-05

    _rtsp = field_validator("stream_url")(check_rtsp)
    _file = field_validator("simulated_source")(check_video_file)

    @model_validator(mode="after")
    def _source_matches_type(self):
        if self.source_type == "webcam":
            raise ValueError("Browser webcam cameras are created by the system.")
        if self.source_type == "rtsp" and not self.stream_url:
            raise ValueError("An IP camera needs a stream address (rtsp://...).")
        if self.source_type == "simulated" and not self.simulated_source:
            raise ValueError("A simulated camera needs a video file name.")
        return self


class CameraCreate(CameraBase):
    branch_id: uuid.UUID


class CameraUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    stream_url: str | None = Field(default=None, max_length=500)
    simulated_source: str | None = Field(default=None, max_length=255)
    frame_interval_seconds: int | None = Field(default=None, ge=1, le=10)
    is_active: bool | None = None

    _rtsp = field_validator("stream_url")(check_rtsp)
    _file = field_validator("simulated_source")(check_video_file)


class ZoneBase(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    zone_type: ZoneType
    # Corners of the zone as fractions of the frame: [[x, y], ...] with x and y from 0 (left/top) to 1 (right/bottom)
    polygon: list[list[float]]
    employee_id: uuid.UUID | None = None  # the seat's employee; only for work_seat zones (CAMR-08)

    _polygon = field_validator("polygon")(check_polygon)


class ZoneCreate(ZoneBase):
    pass


class ZoneUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    zone_type: ZoneType | None = None
    polygon: list[list[float]] | None = None
    employee_id: uuid.UUID | None = None

    _polygon = field_validator("polygon")(check_polygon)


class EmployeeRef(ORMModel):
    id: uuid.UUID
    employee_code: str
    full_name: str


class ZoneOut(ORMModel):
    id: uuid.UUID
    camera_id: uuid.UUID
    name: str
    zone_type: ZoneType
    polygon: list[list[float]]
    employee: EmployeeRef | None


class CameraOut(ORMModel):
    id: uuid.UUID
    branch_id: uuid.UUID
    name: str
    source_type: SourceType
    stream_url: str | None = None  # password hidden
    simulated_source: str | None
    frame_interval_seconds: int
    status: Literal["online", "degraded", "offline"]
    last_seen_at: datetime | None  # the last time frames were analysed
    last_fps: float | None = None  # frames analysed per second at the last heartbeat
    status_changed_at: datetime | None = None
    last_test_at: datetime | None
    last_test_message: str | None
    is_active: bool
    zone_count: int = 0
    zones: list[ZoneOut] = []


class ConnectionTest(BaseModel):
    ok: bool
    message: str
    status: Literal["online", "degraded", "offline"]
