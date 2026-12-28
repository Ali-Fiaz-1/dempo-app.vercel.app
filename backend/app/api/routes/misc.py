"""Audit log and the dashboard summary."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, allowed_branch_ids, require, user_scope
from app.core.permissions import P, Scope
from app.models import AuditLog, Branch, Department, Employee
from app.schemas.common import ORMModel, Page, UtcDatetime

router = APIRouter(tags=["System"])


class AuditOut(ORMModel):
    id: uuid.UUID
    user_id: uuid.UUID | None
    actor_email: str | None
    action: str
    entity: str | None
    entity_id: str | None
    details: dict | None
    ip_address: str | None
    created_at: UtcDatetime  # with a Z, so the app shows local time


@router.get("/audit-logs", response_model=Page[AuditOut], dependencies=[Depends(require(P.AUDIT_VIEW))], summary="Audit log (AUTH-07)")
def list_audit_logs(
    db: DbSession,
    action: str | None = None,
    user_id: uuid.UUID | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[AuditOut]:
    query = select(AuditLog)
    if action:
        query = query.where(AuditLog.action == action)
    if user_id:
        query = query.where(AuditLog.user_id == user_id)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
    return Page(items=[AuditOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size)


class DashboardSummary(BaseModel):
    scope: str
    branches: int
    departments: int
    total_employees: int
    active_employees: int
    on_leave: int
    inactive_employees: int


@router.get("/dashboard/summary", response_model=DashboardSummary, summary="Headline counts for the dashboard")
def dashboard_summary(user: CurrentUser, db: DbSession) -> DashboardSummary:
    scope = user_scope(user)
    allowed = allowed_branch_ids(user)

    emp_q = select(Employee.status, func.count()).group_by(Employee.status)
    br_q = select(func.count()).select_from(Branch).where(Branch.status == "active")
    dep_q = select(func.count()).select_from(Department)
    if scope == Scope.SELF:
        emp_q = emp_q.where(Employee.user_id == user.id)
    elif scope == Scope.TEAM:
        from app.api.scope import limit_to_scope

        emp_q = limit_to_scope(emp_q, user)
    elif allowed is not None:
        emp_q = emp_q.where(Employee.branch_id.in_(allowed))
    if allowed is not None:
        br_q = br_q.where(Branch.id.in_(allowed))
        dep_q = dep_q.where(Department.branch_id.in_(allowed))

    by_status = dict(db.execute(emp_q).all())
    return DashboardSummary(
        scope=scope.value,
        branches=db.scalar(br_q) or 0,
        departments=db.scalar(dep_q) or 0,
        total_employees=sum(by_status.values()),
        active_employees=by_status.get("active", 0),
        on_leave=by_status.get("on_leave", 0),
        inactive_employees=by_status.get("inactive", 0),
    )


class ChartDay(BaseModel):
    day: str
    label: str
    value: float | None


class LowPerformer(BaseModel):
    employee_id: uuid.UUID
    name: str
    detail: str
    score: float


class ActivityItem(BaseModel):
    kind: str  # attendance | task | leave
    text: str
    at: UtcDatetime


class DashboardCharts(BaseModel):
    attendance: list[ChartDay]  # % of people present (on time or late) on each of the last 7 days
    efficiency: list[ChartDay]  # average efficiency score on each of the last 14 days (None: no scores)
    average_efficiency: float | None
    efficiency_change: float | None  # this week's average minus last week's
    low_performers: list[LowPerformer]
    activities: list[ActivityItem]
    total_people: int
    present_today: int
    tasks_completed: float | None  # % of tasks due in the last 30 days that are done (None: no tasks)


@router.get("/dashboard/charts", response_model=DashboardCharts, summary="Charts for the manager dashboard (people in my reach)")
def dashboard_charts(user: CurrentUser, db: DbSession) -> DashboardCharts:
    from datetime import timedelta

    from app.api.scope import limit_to_scope
    from app.models import Attendance, DailyScore, LeaveRequest, Task
    from app.services import attendance_service as att

    today = att.today_local()
    people = limit_to_scope(select(Employee.id), user).where(Employee.status != "inactive")
    ids = [r for r in db.scalars(people)]
    total = len(ids) or 1

    days7 = [today - timedelta(days=i) for i in range(6, -1, -1)]
    present = dict(
        db.execute(
            select(Attendance.work_date, func.count())
            .where(Attendance.employee_id.in_(ids), Attendance.work_date.in_(days7), Attendance.status.in_(("present", "late")))
            .group_by(Attendance.work_date)
        ).all()
    ) if ids else {}
    attendance = [ChartDay(day=d.isoformat(), label=d.strftime("%a"), value=round(100 * present.get(d, 0) / total, 1)) for d in days7]

    days14 = [today - timedelta(days=i) for i in range(13, -1, -1)]
    avg = dict(
        db.execute(
            select(DailyScore.work_date, func.avg(DailyScore.score))
            .where(DailyScore.employee_id.in_(ids), DailyScore.work_date >= days14[0]).group_by(DailyScore.work_date)
        ).all()
    ) if ids else {}
    efficiency = [ChartDay(day=d.isoformat(), label=d.strftime("%d %b"), value=round(float(avg[d]), 1) if d in avg else None) for d in days14]
    this_week = [x.value for x in efficiency[7:] if x.value is not None]
    last_week = [x.value for x in efficiency[:7] if x.value is not None]
    mean_now = round(sum(this_week) / len(this_week), 1) if this_week else None
    change = round(mean_now - sum(last_week) / len(last_week), 1) if this_week and last_week else None

    low: list[LowPerformer] = []
    if ids:
        rows = db.execute(
            select(Employee, func.avg(DailyScore.score).label("s"))
            .join(DailyScore, DailyScore.employee_id == Employee.id)
            .where(Employee.id.in_(ids), DailyScore.work_date >= days7[0])
            .group_by(Employee.id).order_by("s").limit(5)
        ).all()
        low = [
            LowPerformer(
                employee_id=e.id, name=e.full_name,
                detail=" · ".join(x for x in (e.department.name if e.department else None, e.position) if x) or "Employee",
                score=round(float(s), 1),
            )
            for e, s in rows
        ]

    items: list[ActivityItem] = []
    if ids:
        for rec, emp in db.execute(
            select(Attendance, Employee).join(Employee, Employee.id == Attendance.employee_id)
            .where(Attendance.employee_id.in_(ids), Attendance.check_in_at.is_not(None)).order_by(Attendance.check_in_at.desc()).limit(6)
        ).all():
            items.append(ActivityItem(kind="attendance", text=f"{emp.full_name} checked in", at=rec.check_in_at))
        for t in db.scalars(select(Task).where(Task.assignee_id.in_(ids)).order_by(Task.created_at.desc()).limit(5)):
            items.append(ActivityItem(kind="task", text=f"Task assigned to {t.assignee.full_name}: {t.title}", at=t.created_at))
        for lv in db.scalars(select(LeaveRequest).where(LeaveRequest.employee_id.in_(ids)).order_by(LeaveRequest.created_at.desc()).limit(4)):
            items.append(ActivityItem(kind="leave", text=f"{lv.employee.full_name} asked for leave ({lv.status})", at=lv.created_at))
    items.sort(key=lambda i: i.at, reverse=True)
    due = []
    if ids:
        now = att.utcnow()
        due = list(db.scalars(select(Task.status).where(Task.assignee_id.in_(ids), Task.due_at >= now - timedelta(days=30), Task.due_at <= now)))
    return DashboardCharts(
        total_people=len(ids), present_today=present.get(today, 0),
        tasks_completed=round(100 * due.count("done") / len(due), 1) if due else None,
        attendance=attendance, efficiency=efficiency, average_efficiency=mean_now, efficiency_change=change, low_performers=low, activities=items[:8]
    )
