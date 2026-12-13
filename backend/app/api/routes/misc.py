"""Roles list, audit log and the Phase 1 dashboard summary."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, allowed_branch_ids, require, user_scope
from app.core.permissions import P, Scope
from app.models import AuditLog, Branch, Department, Employee, Role
from app.schemas.auth import RoleOut
from app.schemas.common import ORMModel, Page

router = APIRouter(tags=["System"])


@router.get(
    "/roles", response_model=list[RoleOut], dependencies=[Depends(require(P.USERS_MANAGE, P.USERS_CREATE_EMPLOYEE, P.SETTINGS_MANAGE))],
    summary="Roles and their permissions",
)
def list_roles(db: DbSession) -> list[RoleOut]:
    return [RoleOut.model_validate(r) for r in db.scalars(select(Role).order_by(Role.name))]


class AuditOut(ORMModel):
    id: uuid.UUID
    user_id: uuid.UUID | None
    actor_email: str | None
    action: str
    entity: str | None
    entity_id: str | None
    details: dict | None
    ip_address: str | None
    created_at: datetime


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
