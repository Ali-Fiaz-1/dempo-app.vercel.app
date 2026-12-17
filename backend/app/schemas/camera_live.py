import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import UtcDatetime

CameraStatus = Literal["online", "degraded", "offline"]


class HeartbeatIn(BaseModel):
    camera_id: uuid.UUID
    frames_analysed: int = Field(ge=0, le=100_000)  # frames the AI analysed for this camera in the period
    period_seconds: float = Field(ge=1, le=600)  # length of the period (send every 30 to 60 seconds)
    error: str | None = Field(default=None, max_length=200)  # e.g. "stream not reachable"; informational
    captured_at: datetime | None = None  # end of the period; default now


class HeartbeatBatch(BaseModel):
    heartbeats: list[HeartbeatIn] = Field(min_length=1, max_length=100)


class CameraHealth(BaseModel):
    camera_id: uuid.UUID
    name: str
    status: CameraStatus
    last_seen_at: UtcDatetime | None
    last_fps: float | None
    expected_fps: float
    status_changed_at: UtcDatetime | None


class HeartbeatResult(BaseModel):
    cameras: list[CameraHealth]
    unknown: int


class ZoneCountIn(BaseModel):
    camera_id: uuid.UUID
    zone_id: uuid.UUID  # an Entry/Exit zone of this camera
    entered: int = Field(ge=0, le=10_000)
    exited: int = Field(ge=0, le=10_000)
    captured_at: datetime | None = None  # end of the counting period; default now


class ZoneCountBatch(BaseModel):
    counts: list[ZoneCountIn] = Field(min_length=1, max_length=500)


class ZoneCountResult(BaseModel):
    stored: int
    skipped: int  # unknown camera, or the zone is not an Entry/Exit zone of that camera


class ZoneAlertIn(BaseModel):
    camera_id: uuid.UUID
    zone_id: uuid.UUID  # a Restricted zone of this camera
    people: int = Field(ge=1, le=1000)
    captured_at: datetime | None = None


class ZoneAlertResult(BaseModel):
    raised: bool  # false when it was a repeat inside the repeat limit (ALRT-10) or the zone is not a restricted zone


class ZoneHeadcount(BaseModel):
    zone_id: uuid.UUID
    zone_name: str
    entered: int
    exited: int


class BranchHeadcount(BaseModel):
    branch_id: uuid.UUID
    branch_name: str
    entered: int
    exited: int
    inside: int  # entered - exited today (never below 0)
    last_update: UtcDatetime | None
    zones: list[ZoneHeadcount]


class Headcount(BaseModel):
    """ATND-06: people counted through Entry/Exit zones on a day (Pakistan time). Nobody is identified."""

    date: str
    branches: list[BranchHeadcount]


class LiveViewOut(BaseModel):
    """CAMR-07. mode: relay (play playback_url as HLS), simulated (play the demo video), unavailable (message says why)."""

    view_id: uuid.UUID
    camera_id: uuid.UUID
    camera_name: str
    mode: Literal["relay", "simulated", "unavailable"]
    playback_url: str | None
    message: str | None
    started_at: UtcDatetime


class ViewLogOut(BaseModel):
    id: uuid.UUID
    camera_id: uuid.UUID
    camera_name: str
    user_id: uuid.UUID | None
    user_name: str | None
    started_at: UtcDatetime
    ended_at: UtcDatetime | None
    duration_seconds: int | None
    ip_address: str | None
