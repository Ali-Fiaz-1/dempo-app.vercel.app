"""Attendance: check-in/out, corrections, lists, daily summary, calendar and closing the day (ATND-03, 04, 07, 10)."""

import calendar as month_calendar
import hmac
import re
import uuid
from collections import Counter
from datetime import UTC, date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, has_permission, require
from app.api.scope import employee_in_scope, limit_to_scope, scoped_employees
from app.core.config import settings
from app.core.permissions import P
from app.models import Attendance, Employee, User
from app.schemas.attendance_records import (
    AttendanceOut,
    CalendarDay,
    CalendarOut,
    CheckInRequest,
    CheckOutRequest,
    CloseDayResult,
    CorrectionRequest,
    DailyRow,
    DailySummary,
    ManualEntryRequest,
    MarkRequest,
    ShiftRef,
    TodayOut,
)
from app.schemas.common import Page
from app.services import attendance_service as svc
from app.services import audit, face_service

router = APIRouter(prefix="/attendance", tags=["Attendance"])

Employee_ = Annotated[User, Depends(require(P.ATTENDANCE_SELF))]
Manager = Annotated[User, Depends(require(P.ATTENDANCE_MANAGE))]
Settings = Annotated[User, Depends(require(P.ATTENDANCE_SETTINGS))]
AnyAttendance = Depends(require(P.ATTENDANCE_MANAGE, P.ATTENDANCE_SELF))
MONTH = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def to_out(record: Attendance) -> AttendanceOut:
    employee = record.employee
    return AttendanceOut(
        id=record.id, employee_id=employee.id, employee_code=employee.employee_code, employee_name=employee.full_name,
        work_date=record.work_date, check_in_at=record.check_in_at, check_out_at=record.check_out_at,
        check_in_local=svc.local_hhmm(record.check_in_at), check_out_local=svc.local_hhmm(record.check_out_at),
        check_in_source=record.check_in_source, check_out_source=record.check_out_source,
        presence_confirmed=record.presence_confirmed, status=record.status, late_minutes=record.late_minutes,
        early_exit_minutes=record.early_exit_minutes, present_minutes=record.present_minutes,
        break_minutes=record.break_minutes, break_count=record.break_count,
        break_over_minutes=svc.break_over_minutes(record, svc.shift_on(employee, record.work_date)), last_detected_at=record.last_detected_at,
        corrected=record.corrected_by_id is not None, correction_reason=record.correction_reason, corrected_at=record.corrected_at,
    )


# ---------------------------------------------------------------- the employee's own day


@router.get("/today", response_model=TodayOut, summary="My day: shift, status and which buttons are available")
def today(user: Employee_, request: Request, db: DbSession) -> TodayOut:
    employee = svc.own_employee(user)
    day = svc.today_local()
    record = svc.get_record(db, employee.id, day)
    holiday = svc.holiday_name(svc.holidays_between(db, day, day), employee.branch_id, day)
    leave = svc.approved_leave_days(db, [employee.id], day, day).get((employee.id, day))
    if leave:
        day_type, note = "leave", leave
    elif holiday:
        day_type, note = "holiday", holiday
    elif not svc.works_on(employee, day):
        day_type, note = "off", None
    else:
        day_type, note = "working", None
    shift = svc.shift_on(employee, day)
    checked_in = record is not None and record.check_in_at is not None
    return TodayOut(
        work_date=day, timezone=settings.timezone, day_type=day_type, note=note,
        shift=ShiftRef.model_validate(shift, from_attributes=True) if shift else None,
        record=to_out(record) if record else None,
        can_check_in=not checked_in, can_check_out=checked_in and record.check_out_at is None,
        network_rule=bool(employee.branch.office_networks),
        on_office_network=svc.on_office_network(employee, audit.client_ip(request)),
        face_mode=employee.branch.face_mode, face_enrolled=face_service.profile_for(db, employee.id) is not None,
    )


@router.post("/check-in", response_model=AttendanceOut, summary="Check in (ATND-03). The entry is labelled manual")
def check_in(body: CheckInRequest, user: Employee_, request: Request, db: DbSession) -> AttendanceOut:
    record = svc.check_in(db, user, body.presence_confirmed, audit.client_ip(request), face_token=body.face_token)
    db.commit()
    return to_out(record)


@router.post("/check-out", response_model=AttendanceOut, summary="Check out (ATND-03)")
def check_out(user: Employee_, request: Request, db: DbSession, body: CheckOutRequest | None = None) -> AttendanceOut:
    record = svc.check_out(db, user, audit.client_ip(request), face_token=body.face_token if body else None)
    db.commit()
    return to_out(record)


# ---------------------------------------------------------------- lists and corrections


@router.get("", response_model=Page[AttendanceOut], dependencies=[AnyAttendance], summary="Attendance entries with filters")
def list_attendance(
    user: CurrentUser,
    db: DbSession,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    employee_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    status_filter: Annotated[str | None, Query(alias="status", pattern="^(present|late|absent)$")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[AttendanceOut]:
    end = date_to or svc.today_local()
    start = date_from or end - timedelta(days=30)
    query = limit_to_scope(select(Attendance).join(Employee, Attendance.employee_id == Employee.id), user)
    query = query.where(Attendance.work_date >= start, Attendance.work_date <= end)
    if employee_id:
        query = query.where(Attendance.employee_id == employee_id)
    if branch_id:
        query = query.where(Employee.branch_id == branch_id)
    if status_filter:
        query = query.where(Attendance.status == status_filter)
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    rows = db.scalars(
        query.order_by(Attendance.work_date.desc(), Employee.employee_code).offset((page - 1) * page_size).limit(page_size)
    ).unique()
    return Page(items=[to_out(r) for r in rows], total=total, page=page, page_size=page_size)


@router.post("", response_model=AttendanceOut, status_code=status.HTTP_201_CREATED, summary="Manager or HR adds a missing entry (ATND-03)")
def manual_entry(body: ManualEntryRequest, actor: Manager, request: Request, db: DbSession) -> AttendanceOut:
    employee = employee_in_scope(db, actor, body.employee_id)
    if body.work_date > svc.today_local():
        raise HTTPException(422, "The date is in the future.")
    record = svc.get_record(db, employee.id, body.work_date)
    created = record is None
    if created:
        record = Attendance(employee_id=employee.id, work_date=body.work_date)
        record.employee = employee
        db.add(record)
    elif record.check_in_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This day already has an entry. Correct it instead.")
    svc.correct(
        db, record, actor, {"check_in_at": body.check_in_at, "check_out_at": body.check_out_at}, body.reason,
        shift=svc.shift_on(employee, body.work_date),
    )
    db.flush()
    audit.record(
        db, "attendance_added", user=actor, entity="attendance", entity_id=record.id,
        details={"employee": employee.employee_code, "date": str(body.work_date), "reason": body.reason}, request=request,
    )
    db.commit()
    return to_out(record)


@router.post("/mark", response_model=AttendanceOut, summary="Check someone in or out right now from the Team table (manager or HR)")
def mark(body: MarkRequest, actor: Manager, request: Request, db: DbSession) -> AttendanceOut:
    employee = employee_in_scope(db, actor, body.employee_id)
    day = svc.today_local()
    record = svc.get_record(db, employee.id, day)
    now = svc.utcnow().replace(tzinfo=UTC)  # with a time zone, so it is not read as local time
    reason = (body.reason or "").strip() or f"Marked {body.action.replace('_', ' ')} by {actor.full_name}"
    if body.action == "check_in":
        if record is not None and record.check_in_at is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, f"{employee.full_name} is already checked in today.")
        if record is None:
            record = Attendance(employee_id=employee.id, work_date=day)
            record.employee = employee
            db.add(record)
        changes = {"check_in_at": now}
    else:
        if record is None or record.check_in_at is None:
            raise HTTPException(status.HTTP_409_CONFLICT, f"{employee.full_name} has not checked in today.")
        if record.check_out_at is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, f"{employee.full_name} is already checked out today.")
        changes = {"check_out_at": now}
    svc.correct(db, record, actor, changes, reason, shift=svc.shift_on(employee, day))
    db.flush()
    audit.record(
        db, f"attendance_marked_{body.action}", user=actor, entity="attendance", entity_id=record.id,
        details={"employee": employee.employee_code, "date": str(day), "reason": reason}, request=request,
    )
    db.commit()
    return to_out(record)


@router.patch("/{record_id}", response_model=AttendanceOut, summary="Correct an entry; a reason is mandatory (ATND-03)")
def correct_entry(record_id: uuid.UUID, body: CorrectionRequest, actor: Manager, request: Request, db: DbSession) -> AttendanceOut:
    record = db.get(Attendance, record_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attendance entry not found.")
    employee = employee_in_scope(db, actor, record.employee_id)
    before = {"check_in": svc.local_hhmm(record.check_in_at), "check_out": svc.local_hhmm(record.check_out_at), "status": record.status}
    changes = body.model_dump(exclude_unset=True, exclude={"reason"})
    if not changes:
        raise HTTPException(422, "Send a new check_in_at or check_out_at.")
    svc.correct(db, record, actor, changes, body.reason, shift=svc.shift_on(employee, record.work_date))
    audit.record(
        db, "attendance_corrected", user=actor, entity="attendance", entity_id=record.id,
        details={
            "employee": employee.employee_code, "date": str(record.work_date), "reason": body.reason, "before": before,
            "after": {"check_in": svc.local_hhmm(record.check_in_at), "check_out": svc.local_hhmm(record.check_out_at), "status": record.status},
        },
        request=request,
    )
    db.commit()
    return to_out(record)


# ---------------------------------------------------------------- daily summary and calendar (ATND-07)


def _status_inputs(db: Session, employees: list[Employee], start: date, end: date):
    ids = [e.id for e in employees]
    records = {}
    if ids:
        for r in db.scalars(select(Attendance).where(Attendance.employee_id.in_(ids), Attendance.work_date >= start, Attendance.work_date <= end)):
            records[(r.employee_id, r.work_date)] = r
    return records, svc.holidays_between(db, start, end), svc.approved_leave_days(db, ids, start, end)


@router.get("/daily", response_model=DailySummary, summary="Daily summary of a branch or all branches (ATND-07)")
def daily_summary(actor: Manager, db: DbSession, day: Annotated[date | None, Query(alias="date")] = None, branch_id: uuid.UUID | None = None) -> DailySummary:
    day = day or svc.today_local()
    query = scoped_employees(actor).where(Employee.status != "inactive").order_by(Employee.employee_code)
    if branch_id:
        query = query.where(Employee.branch_id == branch_id)
    employees = list(db.scalars(query).unique())
    records, holidays, leave = _status_inputs(db, employees, day, day)
    today_ = svc.today_local()
    rows, totals = [], Counter({k: 0 for k in ("present", "late", "absent", "leave", "holiday", "off", "not_marked", "upcoming")})
    for e in employees:
        record = records.get((e.id, day))
        state = svc.derive_status(
            employee=e, record=record, day=day, today=today_, leave_type=leave.get((e.id, day)),
            holiday=svc.holiday_name(holidays, e.branch_id, day),
        )
        if state == "n/a":
            continue
        totals[state] += 1
        rows.append(DailyRow(
            employee_id=e.id, employee_code=e.employee_code, employee_name=e.full_name, branch_id=e.branch_id, branch_name=e.branch.name,
            status=state, check_in_local=svc.local_hhmm(record.check_in_at) if record else None,
            check_out_local=svc.local_hhmm(record.check_out_at) if record else None,
            late_minutes=record.late_minutes if record else 0, early_exit_minutes=record.early_exit_minutes if record else 0,
            break_minutes=record.break_minutes if record else 0, check_in_source=record.check_in_source if record else None,
        ))
    totals["employees"] = len(rows)
    return DailySummary(date=day, totals=dict(totals), rows=rows)


@router.get("/calendar", response_model=CalendarOut, dependencies=[AnyAttendance], summary="Monthly calendar of one employee (ATND-07)")
def monthly_calendar(
    user: CurrentUser, db: DbSession, month: Annotated[str, Query(description="YYYY-MM")], employee_id: uuid.UUID | None = None,
) -> CalendarOut:
    if not MONTH.match(month):
        raise HTTPException(422, "Month must look like 2026-12.")
    employee = employee_in_scope(db, user, employee_id) if employee_id else svc.own_employee(user)
    if employee.user_id != user.id and not has_permission(user, P.ATTENDANCE_MANAGE):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only see your own calendar.")
    year, number = int(month[:4]), int(month[5:])
    first, last = date(year, number, 1), date(year, number, month_calendar.monthrange(year, number)[1])
    records, holidays, leave = _status_inputs(db, [employee], first, last)
    today_ = svc.today_local()
    days, totals = [], Counter()
    day = first
    while day <= last:
        record = records.get((employee.id, day))
        holiday = svc.holiday_name(holidays, employee.branch_id, day)
        leave_type = leave.get((employee.id, day))
        state = svc.derive_status(employee=employee, record=record, day=day, today=today_, leave_type=leave_type, holiday=holiday)
        totals[state] += 1
        days.append(CalendarDay(
            date=day, weekday=WEEKDAYS[day.weekday()], status=state,
            check_in_local=svc.local_hhmm(record.check_in_at) if record else None,
            check_out_local=svc.local_hhmm(record.check_out_at) if record else None,
            late_minutes=record.late_minutes if record else 0, early_exit_minutes=record.early_exit_minutes if record else 0,
            note=holiday or leave_type,
        ))
        day += timedelta(days=1)
    return CalendarOut(employee_id=employee.id, employee_name=employee.full_name, month=month, days=days, totals=dict(totals))


# ---------------------------------------------------------------- end of day (ATND-10)


@router.post("/close-day", response_model=CloseDayResult, summary="Close a day now: mark absences (ATND-10). Default: yesterday")
def close_day(actor: Settings, request: Request, db: DbSession, day: Annotated[date | None, Query(alias="date")] = None) -> CloseDayResult:
    day = day or svc.today_local() - timedelta(days=1)
    if day >= svc.today_local():
        raise HTTPException(422, "Only days that are over can be closed.")
    result = svc.close_day(db, day)
    audit.record(db, "day_closed", user=actor, entity="attendance", details={k: str(v) for k, v in result.items()}, request=request)
    db.commit()
    return CloseDayResult(**result)


@router.get("/cron/close-day", response_model=CloseDayResult, include_in_schema=False)
def cron_close_day(request: Request, db: DbSession, authorization: Annotated[str | None, Header()] = None) -> CloseDayResult:
    """Called by the scheduler (Vercel Cron sends `Authorization: Bearer <CRON_SECRET>`) shortly after midnight."""
    if not settings.cron_secret:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The scheduler is not configured.")
    expected = f"Bearer {settings.cron_secret}"
    if authorization is None or not hmac.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not allowed.")
    result = svc.close_day(db, svc.today_local() - timedelta(days=1))
    audit.record(db, "day_closed", actor_email="scheduler", entity="attendance", details={k: str(v) for k, v in result.items()}, request=request)
    db.commit()
    return CloseDayResult(**result)
