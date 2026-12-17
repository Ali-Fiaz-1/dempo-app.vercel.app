"""Alert history and acknowledgement (ALRT-07). The alerts themselves are raised by app/services/alerts.py."""

import uuid
from datetime import date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, require
from app.core.permissions import P
from app.models import Alert, Employee
from app.schemas.alert import AlertOut, AlertSummary
from app.schemas.common import Page
from app.services import alerts as svc
from app.services import attendance_service as att
from app.services import audit

router = APIRouter(prefix="/alerts", tags=["Alerts"])

Viewer = Annotated[object, Depends(require(P.ALERTS_VIEW, P.ALERTS_SELF))]
Admin = Annotated[object, Depends(require(P.SETTINGS_MANAGE))]


def _out(alert: Alert) -> AlertOut:
    return AlertOut(
        id=alert.id, kind=alert.kind, kind_label=svc.KINDS.get(alert.kind, alert.kind), severity=alert.severity, title=alert.title,
        body=alert.body, employee_id=alert.employee_id, employee_name=alert.employee.full_name if alert.employee else None,
        branch_id=alert.branch_id, branch_name=alert.branch.name if alert.branch else None, link=alert.link,
        triggered_at=alert.triggered_at, acknowledged_at=alert.acknowledged_at,
        acknowledged_by_name=alert.acknowledged_by.full_name if alert.acknowledged_by else None, can_acknowledge=True,
    )


@router.get("", response_model=Page[AlertOut], summary="Alert history with filters (type, severity, date, employee)")
def history(
    user: CurrentUser, db: DbSession, _: Viewer,
    kind: str | None = None,
    severity: Annotated[str | None, Query(pattern="^(low|medium|high|critical)$")] = None,
    employee_id: uuid.UUID | None = None,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    acknowledged: bool | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[AlertOut]:
    query = svc.visible_to(user, select(Alert))
    if kind:
        query = query.where(Alert.kind == kind)
    if severity:
        query = query.where(Alert.severity == severity)
    if employee_id:
        query = query.where(Alert.employee_id == employee_id)
    if date_from:
        query = query.where(Alert.triggered_at >= att.at_local(date_from, datetime.min.time()))
    if date_to:
        query = query.where(Alert.triggered_at < att.at_local(date_to + timedelta(days=1), datetime.min.time()))
    if acknowledged is not None:
        query = query.where(Alert.acknowledged_at.is_not(None) if acknowledged else Alert.acknowledged_at.is_(None))
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    rows = db.scalars(query.order_by(Alert.triggered_at.desc(), Alert.id).offset((page - 1) * page_size).limit(page_size)).unique()
    return Page(items=[_out(a) for a in rows], total=total, page=page, page_size=page_size)


@router.get("/summary", response_model=AlertSummary, summary="Open alerts for the dashboard")
def summary(user: CurrentUser, db: DbSession, _: Viewer) -> AlertSummary:
    base = svc.visible_to(user, select(Alert.kind, Alert.severity).where(Alert.acknowledged_at.is_(None)))
    rows = db.execute(base).all()
    by_kind: dict[str, int] = {}
    for kind, _severity in rows:
        by_kind[kind] = by_kind.get(kind, 0) + 1
    return AlertSummary(open=len(rows), critical_open=sum(1 for _, s in rows if s == "critical"), by_kind=by_kind)


@router.post("/{alert_id}/acknowledge", response_model=AlertOut, summary="Acknowledge an alert (stores who and when)")
def acknowledge(alert_id: uuid.UUID, request: Request, user: CurrentUser, db: DbSession, _: Viewer) -> AlertOut:
    alert = db.scalar(svc.visible_to(user, select(Alert).where(Alert.id == alert_id)))
    if alert is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alert not found.")
    if alert.acknowledged_at is None:
        alert.acknowledged_by_id, alert.acknowledged_at = user.id, att.utcnow()
        audit.record(db, "alert_acknowledged", user=user, entity="alert", entity_id=alert.id, details={"kind": alert.kind}, request=request)
        db.commit()
        db.refresh(alert)
    return _out(alert)


@router.post("/run", summary="Run the time-based alert rules now (scheduler or Super Admin)")
def run_now(user: CurrentUser, db: DbSession, _: Admin) -> dict[str, int]:
    employees = list(db.scalars(select(Employee).where(Employee.status != "inactive")).unique())
    raised = svc.run_time_rules(db, employees)
    db.commit()
    return {"raised": raised}
