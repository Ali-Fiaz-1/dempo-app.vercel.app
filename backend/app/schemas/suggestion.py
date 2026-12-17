import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SuggestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rule: int
    priority: str
    title: str
    evidence: list[str]
    action: str
    employee_id: uuid.UUID | None
    employee_name: str | None
    branch_id: uuid.UUID
    branch_name: str
    status: str
    note: str | None
    history: list[dict]
    created_at: datetime
    decided_at: datetime | None


class SuggestionPage(BaseModel):
    total: int
    new: int
    items: list[SuggestionOut]


class StatusIn(BaseModel):
    status: Literal["accepted", "dismissed", "done"]
    note: str | None = Field(default=None, max_length=500)


class RunOut(BaseModel):
    created: int


class PredictionOut(BaseModel):
    employee_id: uuid.UUID
    employee_name: str
    enough_data: bool
    days: int
    needed: int
    label: str | None
    expected: float | None
    slope: float | None


class WebhookOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    url: str
    events: list[str]
    is_active: bool
    last_status: str | None
    last_at: datetime | None
    secret: str | None = None  # only sent once, when the webhook is created


class WebhookIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    url: str = Field(min_length=8, max_length=500)
    events: list[Literal["alert", "suggestion"]] = Field(min_length=1)
    is_active: bool = True


class ReportOut(BaseModel):
    key: str
    title: str
    subtitle: str
    summary: str
    columns: list[str]
    rows: list[list]
    totals: dict = {}
