import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=2000)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: list[Turn] = Field(default_factory=list, max_length=8)
    level: Literal["simple", "detailed"] = "simple"  # simple = no technical words; detailed = every step and reason
    visible_routes: list[str] = Field(default_factory=list, max_length=60)  # the pages this person has in the menu
    current_route: str | None = Field(default=None, max_length=100)


class Action(BaseModel):
    """Something the assistant offers to do. The app asks the person to confirm before it happens."""

    type: Literal["navigate", "apply_leave", "check_in", "check_out", "mark_notifications_read"]
    label: str = Field(max_length=120)
    route: str | None = None
    leave_type: Literal["annual", "sick", "casual"] | None = None
    start_date: date | None = None
    end_date: date | None = None
    reason: str | None = Field(default=None, max_length=300)


class ChatOut(BaseModel):
    answer: str
    actions: list[Action] = []
    mode: Literal["claude", "gemini", "guide"]
    suggestions: list[str] = []


class AssistantStatus(BaseModel):
    mode: Literal["claude", "gemini", "guide"]
    per_hour: int
    used_this_hour: int


ROUTE_RE = re.compile(r"^/[a-z-]+$")
