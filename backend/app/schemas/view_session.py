import uuid
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import UtcDatetime

ViewKind = Literal["screen", "webcam"]
ViewStatus = Literal["requested", "accepted", "declined", "ended", "expired"]


class ViewRequest(BaseModel):
    employee_id: uuid.UUID
    kind: ViewKind


class Signal(BaseModel):
    n: int  # running number, so a client can ask only for what is new
    sender: Literal["viewer", "employee"]
    type: Literal["offer", "answer", "candidate"]
    data: Any


class SignalIn(BaseModel):
    type: Literal["offer", "answer", "candidate"]
    data: Any = Field(description="The WebRTC description or ICE candidate, as the browser made it")


class DeclineIn(BaseModel):
    # declined: the person said no; not_supported: the device cannot share (a phone has no screen sharing);
    # permission_denied: the browser's own prompt was refused
    reason: Literal["declined", "not_supported", "permission_denied"] = "declined"


class IceServer(BaseModel):
    urls: list[str]
    username: str | None = None
    credential: str | None = None


class ViewSessionOut(BaseModel):
    id: uuid.UUID
    kind: ViewKind
    status: ViewStatus
    viewer_id: uuid.UUID | None
    viewer_name: str | None
    employee_id: uuid.UUID
    employee_name: str
    employee_code: str
    created_at: UtcDatetime
    accepted_at: UtcDatetime | None
    ended_at: UtcDatetime | None
    ended_reason: str | None
    expires_in: int | None = None  # seconds left to answer a request
    you_are: Literal["viewer", "employee"]
    ice_servers: list[IceServer] = []  # only while the view is live (TURN passwords are short-lived)
    relay: bool = False  # a TURN relay is set up on the server
    signals: list[Signal] = []


class ViewHistoryRow(BaseModel):
    id: uuid.UUID
    kind: ViewKind
    status: ViewStatus
    viewer_name: str | None
    created_at: UtcDatetime
    ended_at: UtcDatetime | None
    duration_seconds: int | None
