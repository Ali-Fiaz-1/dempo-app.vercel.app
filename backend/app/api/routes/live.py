"""Live status board (DASH-04) and the employee and HR dashboards (DASH-02, DASH-03)."""

import uuid
from collections import Counter
from datetime import datetime, time, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession, require
from app.api.routes import announcements as annc_routes
from app.api.routes.attendance import daily_summary, monthly_calendar
from app.api.scope import limit_to_scope, scoped_employees
from app.core.config import settings
from app.core.permissions import P
from app.models import Announcement, Attendance, Employee, LeaveRequest, Notification, PostureEvent, Task, User
from app.schemas.live import HrDashboard, LiveRow, LiveStatus, MyDashboard, MyToday
from app.services import announcements as annc
from app.services import attendance_service as att
from app.services import leave_service
from app.services import notifications as notes
from app.services import tasks_service as tasks

router = APIRouter(tags=["Live status and dashboards"])

REFRESH_SECONDS = 10


def _latest_events(db, employee_ids: list[uuid.UUID], since: datetime) -> tuple[dict, dict]:
    """(latest event per employee, latest state-change event per employee) captured since the given time."""
    latest: dict[uuid.UUID, PostureEvent] = {}
    changes: dict[uuid.UUID, list[PostureEvent]] = {}
    if not employee_ids:
        return latest, changes
    rows = db.scalars(
        select(PostureEvent).where(PostureEvent.employee_id.in_(employee_ids), PostureEvent.captured_at >= since).order_by(PostureEvent.captured_at)
    )
    for event in rows:
        latest[event.employee_id] = event
        changes.setdefault(event.employee_id, []).append(event)
    return latest, changes


def _since(events: list[PostureEvent], activity: str) -> datetime | None:
    """Start of the current run of the same activity."""
    start = None
    for event in reversed(events):
        if event.activity != activity:
            break
        start = event.captured_at
    return start


@router.get("/live/status", response_model=LiveStatus, dependencies=[Depends(require(P.MONITORING_VIEW, P.MONITORING_SELF))],
            summary="Live status board: each employee's current state (poll every 10 s)")
def live_status(
    user: CurrentUser,
    db: DbSession,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    state: Annotated[str | None, Query(description="Only rows in this state")] = None,
) -> LiveStatus:
    now, day = att.utcnow(), att.today_local()
    query = scoped_employees(user).where(Employee.status != "inactive").order_by(Employee.full_name)
    if branch_id:
        query = query.where(Employee.branch_id == branch_id)
    if department_id:
        query = query.where(Employee.department_id == department_id)
    employees = [e for e in db.scalars(query).unique() if not e.joining_date or e.joining_date <= day]
    ids = [e.id for e in employees]
    records = {r.employee_id: r for r in db.scalars(select(Attendance).where(Attendance.employee_id.in_(ids), Attendance.work_date == day))} if ids else {}
    holidays = att.holidays_between(db, day, day)
    leave = att.approved_leave_days(db, ids, day, day)
    latest, history = _latest_events(db, ids, att.at_local(day, time(0, 0)))
    fresh_after = now - timedelta(seconds=settings.live_stale_seconds)

    rows, totals = [], Counter()
    for e in employees:
        record = records.get(e.id)
        event = latest.get(e.id)
        fresh = event if event is not None and event.captured_at >= fresh_after and event.activity else None
        since = None
        if (e.id, day) in leave:
            current, source = "on_leave", "leave"
        elif fresh is not None:
            current, source = fresh.activity, "camera"
            since = _since(history[e.id], fresh.activity)
        elif record is not None and record.check_in_at is not None:
            if record.check_out_at is None:
                current, source, since = "present", "attendance", record.check_in_at
            else:
                current, source, since = "checked_out", "attendance", record.check_out_at
        elif att.holiday_name(holidays, e.branch_id, day) or not att.is_working_day(e.branch, day):
            current, source = "off", "calendar"
        elif e.shift is not None and now < att.at_local(day, e.shift.start_time) + timedelta(minutes=e.shift.grace_minutes):
            current, source = "not_started", "attendance"
        else:
            current, source = "absent", "attendance"
        totals[current] += 1
        if state and current != state:
            continue
        rows.append(LiveRow(
            employee_id=e.id, employee_code=e.employee_code, full_name=e.full_name, photo_url=e.photo_url,
            branch_id=e.branch_id, branch_name=e.branch.name, department=e.department.name if e.department else None,
            state=current, source=source, since=since, last_seen_at=event.captured_at if event else None,
            posture=fresh.posture if fresh else None,
            check_in_local=att.local_hhmm(record.check_in_at) if record else None,
            check_out_local=att.local_hhmm(record.check_out_at) if record else None,
            check_in_source=record.check_in_source if record else None, break_minutes=record.break_minutes if record else 0,
        ))
    totals["employees"] = len(employees)
    return LiveStatus(generated_at=now, refresh_seconds=REFRESH_SECONDS, totals=dict(totals), rows=rows)


@router.get("/dashboard/me", response_model=MyDashboard, summary="Employee dashboard: my day, month, tasks, leave and news (DASH-02)")
def my_dashboard(user: CurrentUser, db: DbSession) -> MyDashboard:
    employee = att.own_employee(user)
    day = att.today_local()
    try:
        notes.sync_for_user(db, user)
        db.commit()
    except IntegrityError:
        db.rollback()

    month = day.strftime("%Y-%m")
    calendar = monthly_calendar(user, db, month=month, employee_id=None)
    today_cell = next(d for d in calendar.days if d.date == day)
    holiday = att.holiday_name(att.holidays_between(db, day, day), employee.branch_id, day)
    on_leave = att.approved_leave_days(db, [employee.id], day, day)
    day_type = "leave" if on_leave else "holiday" if holiday else "working" if att.is_working_day(employee.branch, day) else "off"

    mine = list(db.scalars(select(Task).where(Task.assignee_id == employee.id)).unique())
    upcoming = sorted((t for t in mine if t.status != "done"), key=lambda t: t.due_at)[:5]
    unread = db.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))) or 0
    news = db.scalars(annc.visible_to(user).order_by(Announcement.created_at.desc()).limit(5)).unique()
    return MyDashboard(
        employee_id=employee.id, full_name=employee.full_name,
        today=MyToday(date=day, day_type=day_type, status=today_cell.status, check_in_local=today_cell.check_in_local,
                      check_out_local=today_cell.check_out_local, late_minutes=today_cell.late_minutes),
        month=month, attendance_totals=dict(calendar.totals), tasks=tasks.stats(mine),
        upcoming_tasks=[tasks.to_out(db, user, t) for t in upcoming],
        leave_balances=leave_service.balances(db, employee.id, day.year),
        announcements=[annc_routes.to_out(a) for a in news], unread_notifications=unread,
    )


@router.get("/dashboard/hr", response_model=HrDashboard, summary="HR dashboard: headcount, today, pending leave, late arrivals (DASH-03)")
def hr_dashboard(actor: Annotated[User, Depends(require(P.ATTENDANCE_MANAGE))], db: DbSession, branch_id: uuid.UUID | None = None) -> HrDashboard:
    day = att.today_local()
    head_q = limit_to_scope(select(Employee.status, func.count()).group_by(Employee.status), actor)
    pending_q = limit_to_scope(
        select(func.count()).select_from(LeaveRequest).join(Employee, LeaveRequest.employee_id == Employee.id).where(LeaveRequest.status == "pending"), actor
    )
    if branch_id:
        head_q = head_q.where(Employee.branch_id == branch_id)
        pending_q = pending_q.where(Employee.branch_id == branch_id)
    headcount = dict(db.execute(head_q).all())
    summary = daily_summary(actor, db, day=day, branch_id=branch_id)
    late = sorted((r for r in summary.rows if r.status == "late"), key=lambda r: -r.late_minutes)
    return HrDashboard(
        date=day,
        headcount={"active": headcount.get("active", 0), "on_leave": headcount.get("on_leave", 0),
                   "inactive": headcount.get("inactive", 0), "total": sum(headcount.values())},
        today=summary.totals, pending_leave_requests=db.scalar(pending_q) or 0, late_arrivals=late,
    )
