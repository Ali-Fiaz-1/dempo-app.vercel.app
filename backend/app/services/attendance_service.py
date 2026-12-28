"""Attendance rules (ATND-03, 04, 07, 10) in one place.

A working day belongs to a branch's local date. Times are stored as UTC; shift times are local times
(settings.timezone). Definitions used throughout:

- late:  the check-in is later than shift start + grace; late_minutes counts from the shift start.
- early: the check-out is earlier than the shift end; early_exit_minutes counts to the shift end.
- present_minutes: minutes between check-in and check-out that fall inside the shift (Annex B.3).

Automatic attendance from the seat zone (ATND-02, ATND-05), fed by the AI's results:
- check-in: the first detection of the employee in their seat zone during the shift window (labelled "camera");
  a manual check-in made earlier is kept.
- check-out: the last detection, once the employee has been absent for 30 minutes; at the latest the shift end.
  If the employee comes back, the camera check-out is undone.
- breaks: every absence of 5 minutes or more inside the shift adds to break_minutes; time above the shift's break
  allowance is flagged (break_over_minutes).
"""

import ipaddress
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, object_session

from app.core.config import settings
from app.core.timeutil import utcnow
from app.models import Attendance, Branch, Employee, Holiday, LeaveRequest, RosterEntry, Shift, User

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


def nice_time(value) -> str:
    """A time people read easily: 9:05 AM. Takes a time, or a date-time (shown in office time)."""
    if isinstance(value, datetime):
        value = to_local(value)
    return value.strftime("%I:%M %p").lstrip("0")


def nice_date(value) -> str:
    """19 Dec 2026, from a date."""
    return value.strftime("%d %b %Y").lstrip("0")


def nice_date_time(value: datetime) -> str:
    """19 Dec 2026, 9:05 AM (office time)."""
    local = to_local(value)
    return f"{local.strftime('%d %b %Y').lstrip('0')}, {nice_time(local.time())}"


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


def on_office_network(employee, ip: str | None) -> bool | None:
    """None when the branch has no network rule; otherwise whether this address is inside one of its ranges."""
    nets = list(employee.branch.office_networks or [])
    if not nets:
        return None
    try:
        address = ipaddress.ip_address(ip or "")
    except ValueError:
        return False
    return any(address in ipaddress.ip_network(n, strict=False) for n in nets)


def ensure_on_office_network(employee, ip: str | None) -> None:
    if on_office_network(employee, ip) is False:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only check in and out from the office network.")


def face_source(employee: Employee, face_token: str | None, *, proven: bool = False) -> str:
    """Part 3.1 branch rule: 'face' branches need a fresh face proof; the others label the entry by how it was done."""
    from app.services import face_service

    ok = proven or face_service.token_is_valid(face_token, employee.id)
    if employee.branch.face_mode == "face" and not ok:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your branch needs a face check. Use Face check-in.")
    return "face" if ok else "manual"


def check_in(
    db: Session, user: User | None, presence_confirmed: bool, ip: str | None = None, *,
    face_token: str | None = None, employee: Employee | None = None, proven: bool = False,
) -> Attendance:
    """ATND-03: the employee taps Check in (labelled manual), or proves their face (labelled face)."""
    employee = employee or own_employee(user)
    source = face_source(employee, face_token, proven=proven)
    ensure_on_office_network(employee, ip)
    day = today_local()
    record = get_record(db, employee.id, day)
    if record is not None and record.check_in_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already checked in today.")
    if record is None:
        record = Attendance(employee_id=employee.id, work_date=day)
        record.employee = employee
        db.add(record)
    record.check_in_at = utcnow()
    record.check_in_source = source
    record.presence_confirmed = presence_confirmed
    apply_times(record, shift_on(employee, day))
    db.flush()
    return record


def check_out(
    db: Session, user: User | None, ip: str | None = None, *,
    face_token: str | None = None, employee: Employee | None = None, proven: bool = False,
) -> Attendance:
    employee = employee or own_employee(user)
    source = face_source(employee, face_token, proven=proven)
    ensure_on_office_network(employee, ip)
    record = get_record(db, employee.id, today_local())
    if record is None or record.check_in_at is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "You have not checked in today.")
    if record.check_out_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "You have already checked out today.")
    record.check_out_at = max(utcnow(), record.check_in_at + timedelta(seconds=1))
    record.check_out_source = source
    apply_times(record, shift_on(employee, record.work_date))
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


# ---------------------------------------------------------------- the roster (planned shifts per day)


def _roster(session: Session, day: date) -> dict:
    """{employee_id: shift_id or None} planned for a day. Read a month each side at a time (pages walk through many days) and kept for the session."""
    cache = session.info.setdefault("roster", {})
    if day not in cache:
        first, last = day - timedelta(days=31), day + timedelta(days=31)
        fresh: dict = {first + timedelta(days=i): {} for i in range((last - first).days + 1)}
        for r in session.scalars(select(RosterEntry).where(RosterEntry.work_date >= first, RosterEntry.work_date <= last)):
            fresh[r.work_date][r.employee_id] = r.shift_id
        for d, planned in fresh.items():
            cache.setdefault(d, planned)
    return cache[day]


def forget_roster(session: Session) -> None:
    """Call after the roster was changed."""
    session.info.pop("roster", None)


def shift_on(employee: Employee, day: date) -> Shift | None:
    """The shift the employee works on a day: the planned one if the roster has the day, otherwise their usual shift."""
    session = object_session(employee)
    if session is None:
        return employee.shift
    roster = _roster(session, day)
    if employee.id in roster:
        shift_id = roster[employee.id]
        return session.get(Shift, shift_id) if shift_id else None
    return employee.shift


def works_on(employee: Employee, day: date) -> bool:
    """A working day for this person: the roster decides when it has the day, otherwise the branch's weekly offs."""
    session = object_session(employee)
    if session is not None:
        roster = _roster(session, day)
        if employee.id in roster:
            return roster[employee.id] is not None
    return is_working_day(employee.branch, day)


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
    if not works_on(employee, day):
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
        if (employee.id, day) in leave or holiday_name(holidays, employee.branch_id, day) or not works_on(employee, day):
            continue
        record = records.get(employee.id)
        if record is None:
            absent = Attendance(employee_id=employee.id, work_date=day, status="absent")
            absent.employee = employee
            db.add(absent)
            absent_marked += 1
        elif record.check_in_at is not None and record.check_out_at is None and shift_on(employee, day) is not None:
            shift = shift_on(employee, day)
            end = at_local(day, shift.end_time)
            if record.check_in_source == "camera" and record.last_detected_at is not None:
                end, source = min(record.last_detected_at, end), "camera"  # ATND-02: last detection, at most the shift end
            else:
                source = "auto"
            if end > record.check_in_at:
                record.check_out_at, record.check_out_source = end, source
                apply_times(record, shift)
                auto_checkouts += 1
    db.flush()
    return {"date": day, "absent_marked": absent_marked, "auto_checkouts": auto_checkouts}


# ---------------------------------------------------------------- automatic attendance (ATND-02, ATND-05)


def break_over_minutes(record: Attendance, shift: Shift | None) -> int:
    if shift is None:
        return 0
    return max(0, record.break_minutes - shift.break_allowance_minutes)


def _expected_at_work(db: Session, employee: Employee, day: date, cache: dict) -> bool:
    """A working day for this employee (not a weekly off, holiday or approved leave, and after joining)."""
    key = (employee.id, day)
    if key not in cache:
        cache[key] = (
            employee.status != "inactive" and shift_on(employee, day) is not None
            and (employee.joining_date is None or employee.joining_date <= day)
            and works_on(employee, day)
            and not holiday_name(holidays_between(db, day, day), employee.branch_id, day)
            and not approved_leave_days(db, [employee.id], day, day)
        )
    return cache[key]


def register_detection(db: Session, employee: Employee, at: datetime, present: bool, cache: dict | None = None) -> None:
    """One AI result for an employee's seat zone at `at` (UTC): present (seen at the seat) or absent."""
    cache = {} if cache is None else cache
    day = to_local(at).date()
    if not _expected_at_work(db, employee, day, cache):
        return
    shift = shift_on(employee, day)
    start, end = at_local(day, shift.start_time), at_local(day, shift.end_time)
    if not (start <= at <= end):
        return  # outside the shift window
    record = get_record(db, employee.id, day)
    min_break = timedelta(minutes=settings.break_min_minutes)

    if present:
        if record is None:
            record = Attendance(employee_id=employee.id, work_date=day, presence_confirmed=True)
            record.employee = employee
            db.add(record)
        if record.check_in_at is None:
            record.check_in_at, record.check_in_source, record.presence_confirmed = at, "camera", True
        last = record.last_detected_at
        if last is not None and at > last:
            if at - last >= min_break:
                record.break_minutes += minutes_between(last, at)
                record.break_count += 1
            if record.check_out_source == "camera":  # back at the seat: the camera check-out no longer holds
                record.check_out_at = record.check_out_source = None
        if last is None or at > last:
            record.last_detected_at = at
        apply_times(record, shift)
        db.flush()
        return

    if (
        record is not None and record.check_in_source == "camera" and record.check_out_at is None
        and record.last_detected_at is not None
        and at - record.last_detected_at >= timedelta(minutes=settings.auto_checkout_absent_minutes)
    ):
        record.check_out_at, record.check_out_source = record.last_detected_at, "camera"
        apply_times(record, shift)
        db.flush()
