"""Leave rules (ATND-09): working-day counting, yearly quotas and balances."""

import uuid
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Employee, LeavePolicy, LeaveRequest
from app.schemas.leave import LeaveBalanceItem
from app.services import attendance_service as att

LEAVE_TYPES = ("annual", "sick", "casual")
DEFAULT_QUOTAS = {"annual": 14, "sick": 8, "casual": 10}  # dummy starting values; the Super Admin or HR edits them


def quotas(db: Session) -> dict[str, int]:
    stored = {p.leave_type: p.yearly_days for p in db.scalars(select(LeavePolicy))}
    return {t: stored.get(t, DEFAULT_QUOTAS[t]) for t in LEAVE_TYPES}


def count_working_days(db: Session, employee: Employee, start: date, end: date) -> int:
    """Days in the range that are working days of the employee's branch and not holidays."""
    holidays = att.holidays_between(db, start, end)
    days, day = 0, start
    while day <= end:
        if att.is_working_day(employee.branch, day) and not att.holiday_name(holidays, employee.branch_id, day):
            days += 1
        day += timedelta(days=1)
    return days


def days_by_status(db: Session, employee_id: uuid.UUID, year: int, status: str) -> dict[str, int]:
    """Days per leave type of this employee's requests with the given status that start in the year."""
    rows = db.scalars(
        select(LeaveRequest).where(
            LeaveRequest.employee_id == employee_id, LeaveRequest.status == status,
            LeaveRequest.start_date >= date(year, 1, 1), LeaveRequest.start_date <= date(year, 12, 31),
        )
    )
    totals = dict.fromkeys(LEAVE_TYPES, 0)
    for request in rows:
        totals[request.leave_type] += request.days
    return totals


def balances(db: Session, employee_id: uuid.UUID, year: int) -> list[LeaveBalanceItem]:
    quota = quotas(db)
    used, pending = days_by_status(db, employee_id, year, "approved"), days_by_status(db, employee_id, year, "pending")
    return [
        LeaveBalanceItem(leave_type=t, quota=quota[t], used=used[t], pending=pending[t], remaining=quota[t] - used[t] - pending[t])
        for t in LEAVE_TYPES
    ]


def overlapping(db: Session, employee_id: uuid.UUID, start: date, end: date) -> LeaveRequest | None:
    return db.scalar(
        select(LeaveRequest).where(
            LeaveRequest.employee_id == employee_id, LeaveRequest.status.in_(("pending", "approved")),
            LeaveRequest.start_date <= end, LeaveRequest.end_date >= start,
        )
    )
