"""Leave requests, approval and balances (ATND-09)."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, has_permission, require
from app.api.scope import employee_in_scope, limit_to_scope
from app.core.permissions import P
from app.core.timeutil import utcnow
from app.models import Attendance, Employee, LeavePolicy, LeaveRequest, User
from app.schemas.common import Page
from app.schemas.leave import (
    LeaveBalanceOut,
    LeaveDecision,
    LeavePolicyItem,
    LeavePolicyUpdate,
    LeaveRequestCreate,
    LeaveRequestOut,
)
from app.services import attendance_service as att
from app.services import audit, leave_service
from app.services import notifications as notes

router = APIRouter(prefix="/leave", tags=["Leave"])

EmployeeUser = Annotated[User, Depends(require(P.ATTENDANCE_SELF))]
Approver = Annotated[User, Depends(require(P.ATTENDANCE_APPROVE))]
SettingsUser = Annotated[User, Depends(require(P.ATTENDANCE_SETTINGS))]
AnyAttendance = Depends(require(P.ATTENDANCE_MANAGE, P.ATTENDANCE_SELF, P.ATTENDANCE_APPROVE))


def _get(db: Session, request_id: uuid.UUID) -> LeaveRequest:
    leave = db.get(LeaveRequest, request_id)
    if leave is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leave request not found.")
    return leave


def _policy_items(db: Session) -> list[LeavePolicyItem]:
    return [LeavePolicyItem(leave_type=t, yearly_days=d) for t, d in leave_service.quotas(db).items()]


@router.get("/policy", response_model=list[LeavePolicyItem], dependencies=[AnyAttendance], summary="Yearly days for each leave type")
def get_policy(db: DbSession) -> list[LeavePolicyItem]:
    return _policy_items(db)


@router.put("/policy", response_model=list[LeavePolicyItem], summary="Change the yearly days of leave types")
def set_policy(body: LeavePolicyUpdate, actor: SettingsUser, request: Request, db: DbSession) -> list[LeavePolicyItem]:
    for item in body.policies:
        row = db.get(LeavePolicy, item.leave_type)
        if row is None:
            db.add(LeavePolicy(leave_type=item.leave_type, yearly_days=item.yearly_days))
        else:
            row.yearly_days = item.yearly_days
    audit.record(db, "leave_policy_changed", user=actor, entity="leave_policy", details={i.leave_type: i.yearly_days for i in body.policies}, request=request)
    db.commit()
    return _policy_items(db)


@router.get("/balance", response_model=LeaveBalanceOut, dependencies=[AnyAttendance], summary="Leave balance of a year (default: mine, this year)")
def balance(
    user: CurrentUser, db: DbSession, employee_id: uuid.UUID | None = None, year: Annotated[int | None, Query(ge=2000, le=2100)] = None
) -> LeaveBalanceOut:
    employee = employee_in_scope(db, user, employee_id) if employee_id else att.own_employee(user)
    if employee.user_id != user.id and not has_permission(user, P.ATTENDANCE_MANAGE, P.ATTENDANCE_APPROVE):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only see your own balance.")
    year = year or att.today_local().year
    return LeaveBalanceOut(employee_id=employee.id, year=year, balances=leave_service.balances(db, employee.id, year))


@router.post("/requests", response_model=LeaveRequestOut, status_code=status.HTTP_201_CREATED, summary="Request leave")
def create_request(body: LeaveRequestCreate, user: EmployeeUser, request: Request, db: DbSession) -> LeaveRequestOut:
    employee = att.own_employee(user)
    if body.start_date.year != body.end_date.year:
        raise HTTPException(422, "A request cannot span two years. Send one request for each year.")
    days = leave_service.count_working_days(db, employee, body.start_date, body.end_date)
    if days == 0:
        raise HTTPException(422, "These dates have no working days (weekly offs and holidays are not counted).")
    clash = leave_service.overlapping(db, employee.id, body.start_date, body.end_date)
    if clash is not None:
        when = f"{att.nice_date(clash.start_date)} to {att.nice_date(clash.end_date)}"
        raise HTTPException(status.HTTP_409_CONFLICT, f"You already have a {clash.status} request for {when}.")
    item = next(b for b in leave_service.balances(db, employee.id, body.start_date.year) if b.leave_type == body.leave_type)
    if days > item.remaining:
        raise HTTPException(422, f"Not enough {body.leave_type} leave: {days} day(s) requested, {item.remaining} left this year.")
    leave = LeaveRequest(
        employee_id=employee.id, leave_type=body.leave_type, start_date=body.start_date, end_date=body.end_date,
        days=days, reason=body.reason, status="pending",
    )
    db.add(leave)
    db.flush()
    audit.record(
        db, "leave_requested", user=user, entity="leave", entity_id=leave.id,
        details={"type": body.leave_type, "from": str(body.start_date), "to": str(body.end_date), "days": days}, request=request,
    )
    db.commit()
    db.refresh(leave)
    return LeaveRequestOut.model_validate(leave)


@router.get("/requests", response_model=Page[LeaveRequestOut], dependencies=[AnyAttendance], summary="Leave requests I may see")
def list_requests(
    user: CurrentUser,
    db: DbSession,
    status_filter: Annotated[Literal["pending", "approved", "rejected", "cancelled"] | None, Query(alias="status")] = None,
    employee_id: uuid.UUID | None = None,
    year: Annotated[int | None, Query(ge=2000, le=2100)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[LeaveRequestOut]:
    query = limit_to_scope(select(LeaveRequest).join(Employee, LeaveRequest.employee_id == Employee.id), user)
    if status_filter:
        query = query.where(LeaveRequest.status == status_filter)
    if employee_id:
        query = query.where(LeaveRequest.employee_id == employee_id)
    if year:
        query = query.where(func.extract("year", LeaveRequest.start_date) == year)
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    rows = db.scalars(query.order_by(LeaveRequest.start_date.desc()).offset((page - 1) * page_size).limit(page_size)).unique()
    return Page(items=[LeaveRequestOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size)


@router.get("/requests/{request_id}", response_model=LeaveRequestOut, dependencies=[AnyAttendance], summary="One leave request")
def get_request(request_id: uuid.UUID, user: CurrentUser, db: DbSession) -> LeaveRequestOut:
    leave = _get(db, request_id)
    employee_in_scope(db, user, leave.employee_id)
    return LeaveRequestOut.model_validate(leave)


def _decide_check(db: Session, actor: User, leave: LeaveRequest) -> None:
    employee_in_scope(db, actor, leave.employee_id)
    if leave.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, f"This request is already {leave.status}.")
    if leave.employee.user_id == actor.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "You cannot decide your own leave request. Ask another approver.")


def _tell_employee(db: Session, leave: LeaveRequest, decision: str) -> None:
    notes.notify(
        db, leave.employee.user_id, kind=f"leave_{decision}", title=f"Leave {decision}: {att.nice_date(leave.start_date)} to {att.nice_date(leave.end_date)}",
        body=leave.decision_comment, link="/leave", entity="leave", entity_id=leave.id,
    )


@router.post("/requests/{request_id}/approve", response_model=LeaveRequestOut, summary="Approve: the calendar and the balance update")
def approve(request_id: uuid.UUID, body: LeaveDecision, actor: Approver, request: Request, db: DbSession) -> LeaveRequestOut:
    leave = _get(db, request_id)
    _decide_check(db, actor, leave)
    quota = leave_service.quotas(db)[leave.leave_type]
    used = leave_service.days_by_status(db, leave.employee_id, leave.start_date.year, "approved")[leave.leave_type]
    if used + leave.days > quota:
        raise HTTPException(422, f"Not enough {leave.leave_type} leave: {quota - used} day(s) left this year.")
    leave.status, leave.decided_by_id, leave.decided_at, leave.decision_comment = "approved", actor.id, utcnow(), body.comment
    # days that were already marked Absent now count as leave
    db.execute(
        delete(Attendance).where(
            Attendance.employee_id == leave.employee_id, Attendance.work_date >= leave.start_date, Attendance.work_date <= leave.end_date,
            Attendance.check_in_at.is_(None),
        )
    )
    audit.record(
        db, "leave_approved", user=actor, entity="leave", entity_id=leave.id,
        details={"employee": leave.employee.employee_code, "days": leave.days}, request=request,
    )
    _tell_employee(db, leave, "approved")
    db.commit()
    db.refresh(leave)
    return LeaveRequestOut.model_validate(leave)


@router.post("/requests/{request_id}/reject", response_model=LeaveRequestOut, summary="Reject; a comment is required")
def reject(request_id: uuid.UUID, body: LeaveDecision, actor: Approver, request: Request, db: DbSession) -> LeaveRequestOut:
    if not body.comment or len(body.comment.strip()) < 3:
        raise HTTPException(422, "Please write a comment so the employee knows why.")
    leave = _get(db, request_id)
    _decide_check(db, actor, leave)
    leave.status, leave.decided_by_id, leave.decided_at, leave.decision_comment = "rejected", actor.id, utcnow(), body.comment.strip()
    audit.record(db, "leave_rejected", user=actor, entity="leave", entity_id=leave.id, details={"employee": leave.employee.employee_code}, request=request)
    _tell_employee(db, leave, "rejected")
    db.commit()
    db.refresh(leave)
    return LeaveRequestOut.model_validate(leave)


@router.post("/requests/{request_id}/cancel", response_model=LeaveRequestOut, summary="Cancel my pending (or future approved) request")
def cancel(request_id: uuid.UUID, user: EmployeeUser, request: Request, db: DbSession) -> LeaveRequestOut:
    leave = _get(db, request_id)
    if leave.employee.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Leave request not found.")
    if not (leave.status == "pending" or (leave.status == "approved" and leave.start_date > att.today_local())):
        raise HTTPException(status.HTTP_409_CONFLICT, "Only a pending request, or an approved one that has not started, can be cancelled.")
    leave.status = "cancelled"
    audit.record(db, "leave_cancelled", user=user, entity="leave", entity_id=leave.id, request=request)
    db.commit()
    db.refresh(leave)
    return LeaveRequestOut.model_validate(leave)
