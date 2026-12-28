import uuid
from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import UtcDatetime

RecordStatus = Literal["present", "late", "absent"]
DayStatus = Literal["present", "late", "absent", "leave", "holiday", "off", "not_marked", "upcoming", "n/a"]


class ShiftRef(BaseModel):
    id: uuid.UUID
    name: str
    start_time: time
    end_time: time
    grace_minutes: int


class AttendanceOut(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    employee_code: str
    employee_name: str
    work_date: date
    check_in_at: UtcDatetime | None
    check_out_at: UtcDatetime | None
    check_in_local: str | None  # HH:MM in the company time zone
    check_out_local: str | None
    check_in_source: str | None  # manual | camera
    check_out_source: str | None  # manual | camera | auto
    presence_confirmed: bool
    status: RecordStatus
    late_minutes: int
    early_exit_minutes: int
    present_minutes: int
    break_minutes: int  # ATND-05: absences of 5 minutes or more from the seat during the shift
    break_count: int
    break_over_minutes: int  # time above the shift's break allowance (flag it when above 0)
    last_detected_at: UtcDatetime | None  # the last time the camera saw the employee at their seat
    corrected: bool
    correction_reason: str | None
    corrected_at: UtcDatetime | None


class CheckInRequest(BaseModel):
    presence_confirmed: bool = False  # the web app saw a person in front of the webcam
    face_token: str | None = None  # proof from POST /face/verify (needed at branches with the face rule)


class CheckOutRequest(BaseModel):
    face_token: str | None = None


class CorrectionRequest(BaseModel):
    """Times without a time zone are read as local (Pakistan) time. Send null to clear a time."""

    reason: str = Field(min_length=3, max_length=300)
    check_in_at: datetime | None = None
    check_out_at: datetime | None = None


class ManualEntryRequest(CorrectionRequest):
    employee_id: uuid.UUID
    work_date: date

    @model_validator(mode="after")
    def _needs_check_in(self):
        if self.check_in_at is None:
            raise ValueError("A manual entry needs a check-in time.")
        return self


class MarkRequest(BaseModel):
    """A manager checks someone in or out right now, from the Team table."""

    employee_id: uuid.UUID
    action: Literal["check_in", "check_out"]
    reason: str | None = Field(default=None, max_length=300)


class TodayOut(BaseModel):
    work_date: date
    timezone: str
    day_type: Literal["working", "holiday", "off", "leave"]
    note: str | None  # holiday name, or the leave type
    shift: ShiftRef | None
    record: AttendanceOut | None
    can_check_in: bool
    can_check_out: bool
    network_rule: bool = False  # the branch limits check-in to its office network
    on_office_network: bool | None = None  # None when there is no rule
    face_mode: Literal["button", "face_or_button", "face"] = "button"
    face_enrolled: bool = False


class DailyRow(BaseModel):
    employee_id: uuid.UUID
    employee_code: str
    employee_name: str
    branch_id: uuid.UUID
    branch_name: str
    status: DayStatus
    check_in_local: str | None
    check_out_local: str | None
    late_minutes: int
    early_exit_minutes: int
    break_minutes: int = 0
    check_in_source: str | None = None  # manual | camera


class DailySummary(BaseModel):
    date: date
    totals: dict[str, int]  # employees counted per status
    rows: list[DailyRow]


class CalendarDay(BaseModel):
    date: date
    weekday: str
    status: DayStatus
    check_in_local: str | None
    check_out_local: str | None
    late_minutes: int
    early_exit_minutes: int
    note: str | None  # holiday name or leave type


class CalendarOut(BaseModel):
    employee_id: uuid.UUID
    employee_name: str
    month: str  # YYYY-MM
    days: list[CalendarDay]
    totals: dict[str, int]


class CloseDayResult(BaseModel):
    date: date
    absent_marked: int
    auto_checkouts: int
