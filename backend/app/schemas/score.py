import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

LABELS = {"attendance": "Attendance", "active": "Active time", "posture": "Posture", "tasks": "Tasks"}


class Component(BaseModel):
    key: str
    label: str
    value: float | None = Field(description="0 to 100; null when left out")
    weight: int
    included: bool
    points: float = Field(description="what this component adds to the score; the points add up to the score")


class ScoreOut(BaseModel):
    employee_id: uuid.UUID
    employee_name: str
    employee_code: str
    branch_id: uuid.UUID
    branch_name: str
    work_date: date
    score: float
    band: str
    components: list[Component]
    reasons: list[str]
    facts: dict
    camera_coverage: float
    is_final: bool
    computed_at: datetime


class RankRow(BaseModel):
    rank: int
    employee_id: uuid.UUID
    employee_name: str
    employee_code: str
    branch_name: str
    photo_url: str | None
    average: float
    band: str
    days: int


class BranchScore(BaseModel):
    branch_id: uuid.UUID
    branch_name: str
    average: float | None
    employees: int


class Rankings(BaseModel):
    period: Literal["day", "week", "month"]
    start: date
    end: date
    company_average: float | None
    top_performer: RankRow | None
    top: list[RankRow]
    bottom: list[RankRow]
    low_performers: list[RankRow]
    bands: dict[str, int]
    branches: list[BranchScore]
    low_performer_below: float


class GoalRow(BaseModel):
    employee_id: uuid.UUID
    employee_name: str
    employee_code: str
    branch_name: str
    goal: float
    average: float | None
    days_scored: int
    days_at_goal: int
    progress: float = Field(description="average / goal x 100, at most 100")
    on_track: bool


class Goals(BaseModel):
    month: str
    goal: float
    rows: list[GoalRow]


class RuleIn(BaseModel):
    effective_from: date
    weight_attendance: int = Field(ge=0, le=100)
    weight_active: int = Field(ge=0, le=100)
    weight_posture: int = Field(ge=0, le=100)
    weight_tasks: int = Field(ge=0, le=100)
    band_excellent: float = Field(85, ge=1, le=100)
    band_good: float = Field(70, ge=1, le=100)
    band_needs_improvement: float = Field(50, ge=1, le=100)
    low_performer_below: float = Field(70, ge=1, le=100)
    goal_score: float = Field(80, ge=1, le=100)

    @model_validator(mode="after")
    def _check(self):
        if self.weight_attendance + self.weight_active + self.weight_posture + self.weight_tasks != 100:
            raise ValueError("The four weights must add up to 100.")
        if not self.band_excellent > self.band_good > self.band_needs_improvement:
            raise ValueError("Bands must go down: Excellent above Good above Needs improvement.")
        return self


class RuleOut(RuleIn):
    id: uuid.UUID | None
    created_at: datetime | None = None

    @model_validator(mode="after")
    def _check(self):
        return self


class RecalcIn(BaseModel):
    start: date
    end: date
    branch_id: uuid.UUID | None = None

    @model_validator(mode="after")
    def _range(self):
        if self.end < self.start:
            raise ValueError("The end is before the start.")
        if (self.end - self.start).days > 92:
            raise ValueError("Recalculate at most 3 months at a time.")
        return self


class RecalcOut(BaseModel):
    scores: int
    start: date
    end: date
