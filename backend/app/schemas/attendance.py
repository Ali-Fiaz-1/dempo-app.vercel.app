import uuid
from datetime import date, time

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ORMModel


class ShiftBase(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    start_time: time
    end_time: time
    grace_minutes: int = Field(default=10, ge=0, le=120)  # Annex B default
    break_allowance_minutes: int = Field(default=60, ge=0, le=240)

    @model_validator(mode="after")
    def _end_after_start(self):
        if self.end_time <= self.start_time:
            raise ValueError("End time must be after start time (overnight shifts are not supported yet).")
        return self


class ShiftCreate(ShiftBase):
    branch_id: uuid.UUID


class ShiftUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    start_time: time | None = None
    end_time: time | None = None
    grace_minutes: int | None = Field(default=None, ge=0, le=120)
    break_allowance_minutes: int | None = Field(default=None, ge=0, le=240)


class ShiftOut(ORMModel):
    id: uuid.UUID
    branch_id: uuid.UUID
    name: str
    start_time: time
    end_time: time
    grace_minutes: int
    break_allowance_minutes: int
    employee_count: int = 0


class HolidayCreate(BaseModel):
    holiday_date: date
    name: str = Field(min_length=2, max_length=120)
    branch_id: uuid.UUID | None = None  # empty = every branch


class HolidayOut(ORMModel):
    id: uuid.UUID
    holiday_date: date
    name: str
    branch_id: uuid.UUID | None
