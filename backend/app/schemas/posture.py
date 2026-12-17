import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel, UtcDatetime

Posture = Literal["good", "bad", "uncertain"]
Activity = Literal["working", "idle", "inactive", "absent"]
Kind = Literal["change", "minute"]  # a state change, or the 1-minute summary


class PostureEventIn(BaseModel):
    camera_id: uuid.UUID
    zone_id: uuid.UUID | None = None  # the seat zone; it tells the backend which employee this is
    kind: Kind = "change"
    posture: Posture
    activity: Activity | None = None
    confidence: float = Field(ge=0, le=1)
    torso_lean_deg: float | None = None
    neck_forward_ratio: float | None = None
    reasons: list[str] = Field(default_factory=list, max_length=10)
    captured_at: datetime | None = None  # default: now. Without a time zone it is read as local time
    person_index: int | None = None  # informational (the demo numbers the people in a frame)
    frame_index: int | None = None
    video_time_s: float | None = None


class PostureEventBatch(BaseModel):
    events: list[PostureEventIn] = Field(min_length=1, max_length=500)


class WebcamEvent(BaseModel):
    kind: Kind = "minute"
    posture: Posture
    activity: Activity | None = None
    confidence: float = Field(ge=0, le=1)
    torso_lean_deg: float | None = None
    neck_forward_ratio: float | None = None
    reasons: list[str] = Field(default_factory=list, max_length=10)
    captured_at: datetime | None = None


class WebcamBatch(BaseModel):
    events: list[WebcamEvent] = Field(min_length=1, max_length=120)


class AiProfile(BaseModel):
    """The seat employee's AI threshold profile (POST-04)."""

    name: str
    max_neck_deg: float
    max_torso_lean_deg: float
    max_shoulder_tilt_deg: float
    movement_limit: float
    idle_after_minutes: int
    inactive_after_minutes: int


class AiZone(BaseModel):
    id: uuid.UUID
    name: str
    zone_type: Literal["work_seat", "entry_exit", "restricted"]
    polygon: list[list[float]]
    has_employee: bool
    profile: AiProfile | None = None  # seats with an employee only


class AiCamera(BaseModel):
    """What the AI service needs to run one camera."""

    id: uuid.UUID
    name: str
    branch_id: uuid.UUID
    source_type: Literal["rtsp", "simulated"]
    stream_url: str | None  # the real address, with the password; only the service token can read it
    simulated_source: str | None
    frame_interval_seconds: int
    zones: list[AiZone]
    snapshot_requested: bool = False  # send one picture now (the Super Admin wants to draw zones)


class IngestResult(BaseModel):
    stored: int
    skipped_no_consent: int  # the employee has not accepted the monitoring notice (AUTH-11)
    skipped_unknown: int  # the zone does not belong to the camera
    camera_status: str


class PostureEventOut(ORMModel):
    id: uuid.UUID
    employee_id: uuid.UUID | None
    camera_id: uuid.UUID
    zone_id: uuid.UUID | None
    kind: Kind
    posture: Posture
    activity: Activity | None
    confidence: float
    torso_lean_deg: float | None
    neck_forward_ratio: float | None
    reasons: list[str]
    captured_at: UtcDatetime
