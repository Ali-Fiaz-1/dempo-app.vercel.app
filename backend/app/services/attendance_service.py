"""Attendance rules (ATND-03, 04, 07, 10) in one place.

A working day belongs to a branch's local date. Times are stored as UTC; shift times are local times
(settings.timezone). Definitions used throughout:

- late:  the check-in is later than shift start + grace; late_minutes counts from the shift start.
- early: the check-out is earlier than the shift end; early_exit_minutes counts to the shift end.
- present_minutes: minutes between check-in and check-out that fall inside the shift (Annex B.3).
"""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.timeutil import utcnow
from app.models import Attendance, Branch, Employee, Holiday, LeaveRequest, Shift, User

# ---------------------------------------------------------------- time helpers


def tz() -> ZoneInfo:
    return ZoneInfo(settings.timezone)


def today_local() -> date:
    return datetime.now(tz()).date()


def to_local(value: datetime) -> datetime:
    """A stored (UTC) time as local time."""
    return value.replace(tzinfo=UTC).astimezone(tz())


def local_hhmm(value: datetime | None) -> str | None:
    return to_local(value).strftime("%H:%M") if value else None


def to_utc(value: datetime) -> datetime:
    """Any time sent by a client as naive UTC. A time without a time zone is read as local time."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=tz())
    return value.astimezone(UTC).replace(tzinfo=None)


def at_local(day: date, at: time) -> datetime:
    """A local clock time on a day, as UTC."""
    return to_utc(datetime.combine(day, at))


def minutes_between(start: datetime, end: datetime) -> int:
    return int((end - start).total_seconds() // 60)


# ---------------------------------------------------------------- one record


def apply_times(record: Attendance, shift: Shift | None) -> None:
    """Recalculate status and the minute counts from the check-in, check-out and the employee's shift."""
    record.late_minutes = record.early_exit_minutes = record.present_minutes = 0
    if record.check_in_at is None:
        record.status = "absent"
        return
    record.status = "present"
    if shift is None:
        return
    start, end = at_local(record.work_date, shift.start_time), at_local(record.work_date, shift.end_time)
    if record.check_in_at > start + timedelta(minutes=shift.grace_minutes):
        record.late_minutes = minutes_between(start, record.check_in_at)
        record.status = "late"
    if record.check_out_at is not None:
        if record.check_out_at < end:
            record.early_exit_minutes = minutes_between(record.check_out_at, end)
        inside_from, inside_to = max(record.check_in_at, start), min(record.check_out_at, end)
        record.present_minutes = max(0, minutes_between(inside_from, inside_to))


def get_record(db: Session, employee_id, day: date) -> Attendance | None:
    return db.scalar(select(Attendance).where(Attendance.employee_id == employee_id, Attendance.work_date == day))


def own_employee(user: User) -> Employee:
    employee = user.employee
    if employee is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Your account is not linked to an employee record. Ask HR.")
    if employee.status == "inactive":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your employee record is inactive.")
    return employee


def check_in(db: Session, user: User, presence_confirmed: bool) -> Attendance:
    """ATND-03: the employee taps Check in. The entry is labelled manual."""
    employee = own_employee(user)
    day = today_local()
    record = get_record(db, employee.id, day)
    if record is not None and record.check_in_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already checked in today.")
    if record is None:
        record = Attendance(employee_id=employee.id, work_date=day)
        record.employee = employee
        db.add(record)
    record.check_in_at = utcnow()
    record.check_in_source = "manual"
    record.presence_confirmed = presence_confirmed
    apply_times(record, employee.shift)
    db.flush()
    return record


def check_out(db: Session, user: User) -> Attendance:
    employee = own_employee(user)
    record = get_record(db, employee.id, today_local())
    if record is None or record.check_in_at is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "You have not checked in today.")
    if record.check_out_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already checked out today.")
    record.check_out_at = max(utcnow(), record.check_in_at + timedelta(seconds=1))
    record.check_out_source = "manual"
    apply_times(record, employee.shift)
    db.flush()
    return record


def correct(
    db: Session, record: Attendance, actor: User, changes: dict, reason: str, *, shift: Shift | None
) -> None:
    """ATND-03: a manager or HR fixes an entry. The reason is mandatory; the caller writes the audit entry."""
    new_in = to_utc(changes["check_in_at"]) if changes.get("check_in_at") is not None else (None if "check_in_at" in changes else record.check_in_at)
    new_out = to_utc(changes["check_out_at"]) if changes.get("check_out_at") is not None else (None if "check_out_at" in changes else record.check_out_at)
    if new_in is None and new_out is not None:
        raise HTTPException(422, "A check-out needs a check-in.")
    for label, value in (("check-in", new_in), ("check-out", new_out)):
        if value is not None and to_local(value).date() != record.work_date:
            raise HTTPException(422, f"The {label} time must be on {record.work_date}.")
    if new_in is not None and new_out is not None and new_out <= new_in:
        raise HTTPException(422, "The check-out must be after the check-in.")
    if new_in is not None and new_in > utcnow() + timedelta(minutes=5):
        raise HTTPException(422, "The check-in time is in the future.")

    if "check_in_at" in changes:
        record.check_in_at = new_in
        record.check_in_source = "manual" if new_in else None
        record.presence_confirmed = record.presence_confirmed if new_in else False
    if "check_out_at" in changes:
        record.check_out_at = new_out
        record.check_out_source = "manual" if new_out else None
    if new_in is None:
        record.check_out_at, record.check_out_source = None, None
    record.corrected_by_id, record.corrected_at, record.correction_reason = actor.id, utcnow(), reason
    apply_times(record, shift)


# ---------------------------------------------------------------- the status of a day


def is_working_day(branch: Branch, day: date) -> bool:
    return day.weekday() in (branch.working_days or [])


def holidays_between(db: Session, start: date, end: date) -> dict[tuple, str]:
    """{(branch_id or None, date): name}. None means a holiday for every branch."""
    rows = db.scalars(select(Holiday).where(Holiday.holiday_date >= start, Holiday.holiday_date <= end))
    return {(h.branch_id, h.holiday_date): h.name for h in rows}


def holiday_name(holidays: dict[tuple, str], branch_id, day: date) -> str | None:
    return holidays.get((branch_id, day)) or holidays.get((None, day))


def approved_leave_days(db: Session, employee_ids: list, start: date, end: date) -> dict[tuple, str]:
    """{(employee_id, date): leave_type} for approved leave overlapping the range."""
    if not employee_ids:
        return {}
    rows = db.scalars(
        select(LeaveRequest).where(
            LeaveRequest.employee_id.in_(employee_ids), LeaveRequest.status == "approved",
            LeaveRequest.start_date <= end, LeaveRequest.end_date >= start,
        )
    )
    days: dict[tuple, str] = {}
    for leave in rows:
        day = max(leave.start_date, start)
        while day <= min(leave.end_date, end):
            days[(leave.employee_id, day)] = leave.leave_type
            day += timedelta(days=1)
    return days


def derive_status(
    *, employee: Employee, record: Attendance | None, day: date, today: date, leave_type: str | None, holiday: str | None
) -> str:
    """present | late | absent | leave | holiday | off | not_marked | upcoming | n/a"""
    if employee.joining_date and day < employee.joining_date:
        return "n/a"
    if record is not None and record.check_in_at is not None:
        return record.status
    if leave_type:
        return "leave"
    if holiday:
        return "holiday"
    if not is_working_day(employee.branch, day):
        return "off"
    if record is not None and record.status == "absent":
        return "absent"
    if day > today:
        return "upcoming"
    return "not_marked" if day == today else "absent"


# ---------------------------------------------------------------- end of day (ATND-10)


def close_day(db: Session, day: date) -> dict:
    """Mark Absent everyone who should have worked but has no entry, and close open entries at the shift end.

    Safe to run again for the same day. Weekly offs, holidays and approved leave are never marked absent.
    """
    employees = list(db.scalars(select(Employee).where(Employee.status != "inactive")).unique())
    employees = [e for e in employees if not e.joining_date or e.joining_date <= day]
    records = {r.employee_id: r for r in db.scalars(select(Attendance).where(Attendance.work_date == day))}
    holidays = holidays_between(db, day, day)
    leave = approved_leave_days(db, [e.id for e in employees], day, day)

    absent_marked = auto_checkouts = 0
    for employee in employees:
        if (employee.id, day) in leave or holiday_name(holidays, employee.branch_id, day) or not is_working_day(employee.branch, day):
            continue
        record = records.get(employee.id)
        if record is None:
            absent = Attendance(employee_id=employee.id, work_date=day, status="absent")
            absent.employee = employee
            db.add(absent)
            absent_marked += 1
        elif record.check_in_at is not None and record.check_out_at is None and employee.shift is not None:
            end = at_local(day, employee.shift.end_time)
            if end > record.check_in_at:
                record.check_out_at, record.check_out_source = end, "auto"
                apply_times(record, employee.shift)
                auto_checkouts += 1
    db.flush()
    return {"date": day, "absent_marked": absent_marked, "auto_checkouts": auto_checkouts}
