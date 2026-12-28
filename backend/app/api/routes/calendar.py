"""Calendar: one month of the things that concern the signed-in person (shifts, meetings, leave, holidays, task due dates)."""

from datetime import date, time, timedelta
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import or_, select

from app.api.deps import CurrentUser, DbSession, allowed_branch_ids, has_permission
from app.api.scope import scoped_employees
from app.core.permissions import P
from app.models import Employee, Holiday, LeaveRequest, Meeting, MeetingInvitee, Task
from app.services import attendance_service as att

router = APIRouter(prefix="/calendar", tags=["Calendar"])


class CalendarEvent(BaseModel):
    day: date
    kind: str  # holiday | leave | meeting | task | shift
    title: str
    detail: str | None = None
    link: str | None = None


ORDER = {"holiday": 0, "leave": 1, "meeting": 2, "task": 3, "shift": 4}


@router.get("", response_model=list[CalendarEvent], summary="My calendar for one month")
def month_events(user: CurrentUser, db: DbSession, month: Annotated[str, Query(pattern=r"^20\d\d-(0[1-9]|1[0-2])$")]) -> list[CalendarEvent]:
    first = date(int(month[:4]), int(month[5:]), 1)
    last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    lo, hi = att.at_local(first, time.min), att.at_local(last + timedelta(days=1), time.min)
    days = [first + timedelta(days=i) for i in range((last - first).days + 1)]
    events: list[CalendarEvent] = []

    allowed = allowed_branch_ids(user)
    query = select(Holiday).where(Holiday.holiday_date >= first, Holiday.holiday_date <= last)
    if allowed is not None:
        query = query.where(or_(Holiday.branch_id.is_(None), Holiday.branch_id.in_(allowed)))
    holidays = list(db.scalars(query))
    events += [CalendarEvent(day=h.holiday_date, kind="holiday", title=h.name) for h in holidays]

    meetings = db.scalars(
        select(Meeting).outerjoin(MeetingInvitee, MeetingInvitee.meeting_id == Meeting.id).where(
            Meeting.status == "active", Meeting.starts_at >= lo, Meeting.starts_at < hi,
            or_(Meeting.organizer_id == user.id, (MeetingInvitee.user_id == user.id) & (MeetingInvitee.response != "declined")),
        ).order_by(Meeting.starts_at)
    ).unique()
    for m in meetings:
        local = att.to_local(m.starts_at)
        events.append(CalendarEvent(day=local.date(), kind="meeting", title=m.title, detail=att.nice_time(local.time()), link="/meetings"))

    me = user.employee
    others: list = []
    if has_permission(user, P.ATTENDANCE_APPROVE, P.ATTENDANCE_MANAGE):
        others = [e.id for e in db.scalars(scoped_employees(user).where(Employee.status != "inactive")).unique()]
    wanted = set(others) | ({me.id} if me else set())
    if wanted:
        leave = db.scalars(select(LeaveRequest).where(
            LeaveRequest.employee_id.in_(wanted), LeaveRequest.status.in_(("approved", "pending")),
            LeaveRequest.start_date <= last, LeaveRequest.end_date >= first,
        )).unique()
        for item in leave:
            mine = me is not None and item.employee_id == me.id
            if not mine and item.status != "approved":
                continue
            title = "Your leave" if mine else f"{item.employee.full_name} on leave"
            detail = item.leave_type.capitalize() + ("" if item.status == "approved" else " (waiting for approval)")
            day = max(item.start_date, first)
            while day <= min(item.end_date, last):
                events.append(CalendarEvent(day=day, kind="leave", title=title, detail=detail, link="/leave"))
                day += timedelta(days=1)

    if me is not None:
        for t in db.scalars(select(Task).where(Task.assignee_id == me.id, Task.due_at >= lo, Task.due_at < hi)).unique():
            local = att.to_local(t.due_at)
            detail = "Done" if t.status == "done" else f"Due {att.nice_time(local.time())}"
            events.append(CalendarEvent(day=local.date(), kind="task", title=t.title, detail=detail, link=f"/tasks/{t.id}"))
        on_leave = {e.day for e in events if e.kind == "leave" and e.title == "Your leave" and "waiting" not in (e.detail or "")}
        free = {h.holiday_date for h in holidays if h.branch_id in (None, me.branch_id)} | on_leave
        for day in days:
            if day in free or (me.joining_date and day < me.joining_date) or not att.works_on(me, day):
                continue
            shift = att.shift_on(me, day)
            if shift is not None:
                times = f"{att.nice_time(shift.start_time)} - {att.nice_time(shift.end_time)}"
                events.append(CalendarEvent(day=day, kind="shift", title=shift.name, detail=times))

    events.sort(key=lambda e: (e.day, ORDER[e.kind]))
    return events
