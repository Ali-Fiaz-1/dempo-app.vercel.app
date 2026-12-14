import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel, UtcDatetime

Category = Literal["alert", "reminder", "info"]
Audience = Literal["all", "branch", "role"]


class NotificationOut(ORMModel):
    id: uuid.UUID
    category: Category
    kind: str
    severity: str | None
    title: str
    body: str | None
    link: str | None
    entity: str | None
    entity_id: str | None
    read_at: UtcDatetime | None
    created_at: UtcDatetime


class UnreadCount(BaseModel):
    total: int
    alerts: int
    reminders: int
    info: int


class MarkedRead(BaseModel):
    marked: int


class AnnouncementIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    body: str = Field(min_length=1, max_length=5000)
    audience: Audience = "all"
    branch_id: uuid.UUID | None = None  # required for "branch"; optional for "role" (that role in one branch)
    role_id: uuid.UUID | None = None  # required for "role"
    expires_at: datetime | None = None  # without a time zone it is read as Pakistan time


class AnnouncementUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    body: str | None = Field(default=None, min_length=1, max_length=5000)
    audience: Audience | None = None
    branch_id: uuid.UUID | None = None
    role_id: uuid.UUID | None = None
    expires_at: datetime | None = None


class NamedRef(ORMModel):
    id: uuid.UUID
    name: str


class AuthorRef(ORMModel):
    id: uuid.UUID
    full_name: str


class AnnouncementOut(ORMModel):
    id: uuid.UUID
    title: str
    body: str
    audience: Audience
    branch: NamedRef | None
    role: NamedRef | None
    expires_at: UtcDatetime | None
    status: Literal["active", "withdrawn", "expired"]
    created_by: AuthorRef | None
    created_at: UtcDatetime
    updated_at: UtcDatetime
    withdrawn_at: UtcDatetime | None
