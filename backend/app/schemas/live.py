import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel

from app.schemas.attendance_records import DailyRow
from app.schemas.common import UtcDatetime
from app.schemas.leave import LeaveBalanceItem
from app.schemas.notifications import AnnouncementOut
from app.schemas.tasks import TaskOut, TaskStats

# working, idle, inactive, absent come from the AI (DASH-04). Without a recent AI result the attendance decides:
# present (checked in), checked_out, not_started (before shift start + grace), absent, on_leave, off (holiday or weekly off).
LiveState = Literal["working", "idle", "inactive", "absent", "on_leave", "present", "checked_out", "not_started", "off"]


class LiveRow(BaseModel):
    employee_id: uuid.UUID
    employee_code: str
    full_name: str
    photo_url: str | None
    branch_id: uuid.UUID
    branch_name: str
    department: str | None
    state: LiveState
    source: Literal["camera", "attendance", "leave", "calendar"]
    since: UtcDatetime | None  # when the current state started (camera: last state change; attendance: check-in/out)
    last_seen_at: UtcDatetime | None  # latest AI result for this employee today
    posture: Literal["good", "bad", "uncertain"] | None  # from the latest AI result, while it is recent
    check_in_local: str | None
    check_out_local: str | None
    check_in_source: str | None = None  # manual | camera
    break_minutes: int = 0  # ATND-05: today's breaks so far


class LiveStatus(BaseModel):
    generated_at: UtcDatetime
    refresh_seconds: int  # the app asks again after this many seconds (no WebSocket on staging)
    totals: dict[str, int]
    rows: list[LiveRow]


class MyToday(BaseModel):
    date: date
    day_type: str  # working | holiday | off | leave
    status: str  # present | late | absent | leave | holiday | off | not_marked | upcoming | n/a
    check_in_local: str | None
    check_out_local: str | None
    late_minutes: int


class MyDashboard(BaseModel):
    """DASH-02. efficiency_score arrives with the scoring engine in Phase 3."""

    employee_id: uuid.UUID
    full_name: str
    today: MyToday
    month: str
    attendance_totals: dict[str, int]  # this month, per calendar status
    tasks: TaskStats
    upcoming_tasks: list[TaskOut]  # not Done, earliest due first (max 5)
    leave_balances: list[LeaveBalanceItem]
    announcements: list[AnnouncementOut]  # latest 5
    unread_notifications: int
    efficiency_score: float | None = None


class HrDashboard(BaseModel):
    """DASH-03: headcount, today's attendance, pending leave requests and late arrivals."""

    date: date
    headcount: dict[str, int]  # active, on_leave, inactive, total
    today: dict[str, int]  # daily summary totals: present, late, absent, leave, not_marked, ...
    pending_leave_requests: int
    late_arrivals: list[DailyRow]
