import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import UtcDatetime

Kind = Literal["department", "team", "group", "one_to_one"]


def _check_link(value: str | None) -> str | None:
    value = (value or "").strip()
    if not value:
        return None
    if not value.lower().startswith(("https://", "http://")) or " " in value:
        raise ValueError("The meeting link must start with https:// (for example a Google Meet or Zoom link).")
    return value


class MeetingCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    agenda: str | None = Field(default=None, max_length=4000)
    kind: Kind
    starts_at: datetime = Field(description="Without a time zone it is read as local (Pakistan) time")
    duration_minutes: int = Field(default=30, ge=5, le=480)
    link: str | None = Field(default=None, max_length=500)
    department_id: uuid.UUID | None = None
    team_id: uuid.UUID | None = None
    user_ids: list[uuid.UUID] = Field(default_factory=list, description="For a group, or the one person of a one-to-one")

    _link = field_validator("link")(_check_link)


class MeetingUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    agenda: str | None = Field(default=None, max_length=4000)
    starts_at: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=5, le=480)
    link: str | None = Field(default=None, max_length=500)
    cancelled: bool | None = None

    _link = field_validator("link")(_check_link)


class RespondIn(BaseModel):
    response: Literal["accepted", "declined"]


class InviteeOut(BaseModel):
    user_id: uuid.UUID
    full_name: str
    response: str


class MeetingOut(BaseModel):
    id: uuid.UUID
    title: str
    agenda: str | None
    kind: Kind
    starts_at: UtcDatetime
    ends_at: UtcDatetime
    duration_minutes: int
    link: str | None
    status: str
    organizer_id: uuid.UUID
    organizer_name: str
    team_name: str | None
    department_name: str | None
    invitees: list[InviteeOut]
    my_response: str | None  # None when I am the organizer
    can_edit: bool
    counts: dict[str, int]


class PersonChoice(BaseModel):
    id: uuid.UUID
    full_name: str
    role_name: str
    branch_name: str | None
