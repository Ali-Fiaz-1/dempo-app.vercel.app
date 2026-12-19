"""Attendance correction requests: the employee asks, a manager or HR decides ("I forgot to check out")."""

import uuid
from datetime import date, datetime, time, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, require
from app.api.scope import employee_in_scope, limit_to_scope
from app.core.permissions import P
from app.core.timeutil import utcnow
from app.models import Attendance, CorrectionRequest, Employee, User
from app.schemas.common import ORMModel, Page, UtcDatetime
from app.schemas.leave import EmployeeRef, PersonRef
from app.services import alerts, audit
from app.services import attendance_service as att
from app.services import notifications as notes

router = APIRouter(prefix="/corrections", tags=["Attendance corrections"])

EmployeeUser = Annotated[User, Depends(require(P.ATTENDANCE_SELF))]
Approver = Annotated[User, Depends(require(P.ATTENDANCE_APPROVE))]
AnyAttendance = Depends(require(P.ATTENDANCE_MANAGE, P.ATTENDANCE_SELF, P.ATTENDANCE_APPROVE))
LOOKBACK_DAYS = 14  # an employee can ask about the last two weeks; older days need a manager


class CorrectionCreate(BaseModel):
    work_date: date
    check_in_time: time | None = None
    check_out_time: time | None = None
    reason: str = Field(min_length=5, max_length=500)

    @model_validator(mode="after")
    def _something(self):
        if self.check_in_time is None and self.check_out_time is None:
            raise ValueError("Give the check-in time, the check-out time, or both.")
        return self


class CorrectionDecision(BaseModel):
    comment: str | None = Field(default=None, max_length=300)


class CorrectionOut(ORMModel):
    id: uuid.UUID
    employee: EmployeeRef
    work_date: date
    check_in_time: time | None
    check_out_time: time | None
    reason: str
    status: Literal["pending", "approved", "rejected", "cancelled"]
    decided_by: PersonRef | None
    decided_at: UtcDatetime | None
    decision_comment: str | None
    created_at: UtcDatetime


def _get(db: Session, request_id: uuid.UUID) -> CorrectionRequest:
    item = db.get(CorrectionRequest, request_id)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Correction request not found.")
    return item


def _changes(item: CorrectionRequest, record: Attendance | None) -> dict:
    """The times to write, as local clock times (the correction reads a time without a zone as local)."""
    out: dict = {}
    if item.check_in_time is not None:
        out["check_in_at"] = datetime.combine(item.work_date, item.check_in_time)
    if item.check_out_time is not None:
        out["check_out_at"] = datetime.combine(item.work_date, item.check_out_time)
    return out


def _validate_times(item: CorrectionRequest, record: Attendance | None) -> None:
    """The same rules the correction applies, so a bad request is refused now and not when somebody approves it."""
    new_in = item.check_in_time or (att.to_local(record.check_in_at).time() if record and record.check_in_at else None)
    new_out = item.check_out_time or (att.to_local(record.check_out_at).time() if record and record.check_out_at else None)
    if new_in is None:
        raise HTTPException(422, "There is no check-in on that day. Give the check-in time too.")
    if new_out is not None and new_out <= new_in:
        raise HTTPException(422, "The check-out must be after the check-in.")
    if att.to_utc(datetime.combine(item.work_date, new_in)) > utcnow() + timedelta(minutes=5):
        raise HTTPException(422, "That time is in the future.")


@router.post("", response_model=CorrectionOut, status_code=status.HTTP_201_CREATED, summary="Ask for a correction of my check-in or check-out")
def create_request(body: CorrectionCreate, user: EmployeeUser, request: Request, db: DbSession) -> CorrectionOut:
    employee = att.own_employee(user)
    today = att.today_local()
    if body.work_date > today:
        raise HTTPException(422, "That day has not happened yet.")
    if (today - body.work_date).days > LOOKBACK_DAYS:
        raise HTTPException(422, f"You can ask about the last {LOOKBACK_DAYS} days. For an older day, ask your manager.")
    if employee.joining_date and body.work_date < employee.joining_date:
        raise HTTPException(422, "That day is before your joining date.")
    if db.scalar(
        select(CorrectionRequest.id).where(
            CorrectionRequest.employee_id == employee.id, CorrectionRequest.work_date == body.work_date, CorrectionRequest.status == "pending"
        )
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, "You already have a pending request for that day.")
    item = CorrectionRequest(
        employee_id=employee.id,
        work_date=body.work_date,
        check_in_time=body.check_in_time,
        check_out_time=body.check_out_time,
        reason=body.reason.strip(),
        status="pending",
    )
    _validate_times(item, att.get_record(db, employee.id, body.work_date))
    db.add(item)
    db.flush()
    audit.record(
        db,
        "correction_requested",
        user=user,
        entity="correction",
        entity_id=item.id,
        details={"date": str(body.work_date), "reason": item.reason},
        request=request,
    )
    for approver in alerts.branch_managers(db, employee.branch_id) + alerts.hr_staff(db):
        if approver.id != user.id:
            notes.notify(
                db,
                approver.id,
                kind="correction_requested",
                title=f"{employee.full_name} asks to correct {att.nice_date(body.work_date)}",
                body=item.reason,
                link="/attendance",
                entity="correction",
                entity_id=item.id,
            )
    db.commit()
    db.refresh(item)
    return CorrectionOut.model_validate(item)


@router.get("", response_model=Page[CorrectionOut], dependencies=[AnyAttendance], summary="Correction requests I may see")
def list_requests(
    user: CurrentUser,
    db: DbSession,
    status_filter: Annotated[Literal["pending", "approved", "rejected", "cancelled"] | None, Query(alias="status")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[CorrectionOut]:
    query = limit_to_scope(select(CorrectionRequest).join(Employee, CorrectionRequest.employee_id == Employee.id), user)
    if status_filter:
        query = query.where(CorrectionRequest.status == status_filter)
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    rows = db.scalars(query.order_by(CorrectionRequest.created_at.desc()).offset((page - 1) * page_size).limit(page_size)).unique()
    return Page(items=[CorrectionOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size)


def _decide_check(db: Session, actor: User, item: CorrectionRequest) -> None:
    employee_in_scope(db, actor, item.employee_id)
    if item.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, f"This request is already {item.status}.")
    if item.employee.user_id == actor.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "You cannot decide your own request. Ask another approver.")


def _tell(db: Session, item: CorrectionRequest, decision: str) -> None:
    notes.notify(
        db,
        item.employee.user_id,
        kind=f"correction_{decision}",
        title=f"Correction {decision}: {att.nice_date(item.work_date)}",
        body=item.decision_comment,
        link="/attendance",
        entity="correction",
        entity_id=item.id,
    )


@router.post("/{request_id}/approve", response_model=CorrectionOut, summary="Approve: the times are written to the attendance record")
def approve(request_id: uuid.UUID, body: CorrectionDecision, actor: Approver, request: Request, db: DbSession) -> CorrectionOut:
    item = _get(db, request_id)
    _decide_check(db, actor, item)
    employee = item.employee
    record = att.get_record(db, employee.id, item.work_date)
    if record is None:
        record = Attendance(employee_id=employee.id, work_date=item.work_date)
        record.employee = employee
        db.add(record)
    att.correct(db, record, actor, _changes(item, record), f"Employee request: {item.reason}", shift=att.shift_on(employee, item.work_date))
    item.status, item.decided_by_id, item.decided_at, item.decision_comment = "approved", actor.id, utcnow(), body.comment
    db.flush()
    audit.record(
        db,
        "attendance_corrected",
        user=actor,
        entity="attendance",
        entity_id=record.id,
        details={"employee": employee.employee_code, "date": str(item.work_date), "reason": item.reason, "request": str(item.id)},
        request=request,
    )
    _tell(db, item, "approved")
    db.commit()
    db.refresh(item)
    return CorrectionOut.model_validate(item)


@router.post("/{request_id}/reject", response_model=CorrectionOut, summary="Reject; a comment is required")
def reject(request_id: uuid.UUID, body: CorrectionDecision, actor: Approver, request: Request, db: DbSession) -> CorrectionOut:
    if not body.comment or len(body.comment.strip()) < 3:
        raise HTTPException(422, "Please write a comment so the employee knows why.")
    item = _get(db, request_id)
    _decide_check(db, actor, item)
    item.status, item.decided_by_id, item.decided_at, item.decision_comment = "rejected", actor.id, utcnow(), body.comment.strip()
    audit.record(
        db, "correction_rejected", user=actor, entity="correction", entity_id=item.id, details={"employee": item.employee.employee_code}, request=request
    )
    _tell(db, item, "rejected")
    db.commit()
    db.refresh(item)
    return CorrectionOut.model_validate(item)


@router.post("/{request_id}/cancel", response_model=CorrectionOut, summary="Cancel my pending request")
def cancel(request_id: uuid.UUID, user: EmployeeUser, request: Request, db: DbSession) -> CorrectionOut:
    item = _get(db, request_id)
    if item.employee.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Correction request not found.")
    if item.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only a pending request can be cancelled.")
    item.status = "cancelled"
    audit.record(db, "correction_cancelled", user=user, entity="correction", entity_id=item.id, request=request)
    db.commit()
    db.refresh(item)
    return CorrectionOut.model_validate(item)
