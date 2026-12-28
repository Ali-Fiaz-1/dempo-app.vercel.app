"""Reports hub (Part 4.3, REPT-01 to REPT-05): seven reports on screen and as CSV, Excel and PDF."""

import uuid
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status

from app.api.deps import DbSession, allowed_branch_ids, require
from app.api.scope import scoped_employees
from app.core.permissions import P
from app.models import Branch, Employee, User
from app.schemas.suggestion import ReportOut
from app.services import attendance_service as att
from app.services import audit, email, export, reports, weekly_report

router = APIRouter(prefix="/reports", tags=["Reports"])

Viewer = Annotated[User, Depends(require(P.REPORTS_VIEW, P.REPORTS_SELF))]
ReportKey = Literal["employee", "attendance", "performance", "branches", "tasks", "posture", "posture_log", "timesheet"]
MAX_DAYS = 93


def _prepare(db, user: User, start: date | None, end: date | None, branch_id: uuid.UUID | None):
    end = end or att.today_local()
    start = start or end - timedelta(days=29)
    if end < start or (end - start).days >= MAX_DAYS:
        raise HTTPException(422, "Choose a range of at most 3 months.")
    query = scoped_employees(user).where(Employee.status != "inactive")
    label = "All branches"
    if branch_id:
        allowed = allowed_branch_ids(user)
        if allowed is not None and branch_id not in allowed:
            raise HTTPException(403, "You cannot see that branch.")
        query = query.where(Employee.branch_id == branch_id)
        branch = db.get(Branch, branch_id)
        label = branch.name if branch else label
    elif allowed_branch_ids(user) is not None:
        label = "Your scope"
    return list(db.scalars(query).unique()), start, end, label


def _table(db, user, key, start, end, branch_id, employee_id, kind):
    employees, start, end, label = _prepare(db, user, start, end, branch_id)
    return reports.build(db, key, employees, start, end, scope_label=label, employee_id=employee_id, kind=kind)


@router.post("/weekly/send-me", summary="E-mail me this week's summary now (also shows the text)")
def send_my_weekly(user: Annotated[User, Depends(require(P.REPORTS_VIEW))], db: DbSession) -> dict:
    message = weekly_report.build(db, user, *weekly_report.last_week())
    if message is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "There is nobody to report on yet.")
    sent = email.send_email(user.email, *message)
    return {"sent": sent, "to": user.email, "subject": message[0], "text": message[1]}


@router.get("/{key}", response_model=ReportOut, summary="One report as a table")
def report(key: ReportKey, user: Viewer, db: DbSession, start: date | None = None, end: date | None = None, branch_id: uuid.UUID | None = None,
           employee_id: uuid.UUID | None = None, kind: Annotated[str | None, Query(description="posture_log only: change or minute")] = None) -> ReportOut:
    t = _table(db, user, key, start, end, branch_id, employee_id, kind)
    return ReportOut(key=key, title=t.title, subtitle=t.subtitle, summary=t.summary, columns=t.columns, rows=t.rows, totals=t.totals)


@router.get("/{key}/export", summary="One report as a CSV, Excel or PDF file")
def export_report(key: ReportKey, format: Literal["csv", "xlsx", "pdf"], request: Request, user: Viewer, db: DbSession, start: date | None = None,
                  end: date | None = None, branch_id: uuid.UUID | None = None, employee_id: uuid.UUID | None = None,
                  kind: str | None = None) -> Response:
    t = _table(db, user, key, start, end, branch_id, employee_id, kind)
    build, mime, ext = export.FORMATS[format]
    audit.record(db, "report_exported", user=user, entity="report", details={"report": key, "format": format, "rows": len(t.rows)}, request=request)
    db.commit()
    name = f"dempo-{key.replace('_', '-')}-{att.today_local().isoformat()}.{ext}"
    return Response(build(t), media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}"'})
