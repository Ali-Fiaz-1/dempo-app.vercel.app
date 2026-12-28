"""Part 3.1: face enrolment, liveness challenge, verification, HR reset and the kiosk (no photos are stored)."""

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import DbSession, allowed_branch_ids, require
from app.api.scope import employee_in_scope, limit_to_scope
from app.core.permissions import P
from app.models import Employee, FaceProfile, User
from app.services import attendance_service as att
from app.services import audit, face_service

router = APIRouter(prefix="/face", tags=["Face"])

SelfUser = Annotated[User, Depends(require(P.ATTENDANCE_SELF))]
Manager = Annotated[User, Depends(require(P.ATTENDANCE_MANAGE))]
Frames = list[list[float]]


class FaceStatus(BaseModel):
    enrolled: bool
    enrolled_at: datetime | None
    face_mode: str


class ChallengeOut(BaseModel):
    challenge_id: uuid.UUID
    action: str
    expires_in: int


class CaptureIn(BaseModel):
    challenge_id: uuid.UUID
    frames: Frames = Field(description="3 to 10 face codes (128 numbers each) taken while the challenge is shown")


class VerifyOut(BaseModel):
    matched: bool
    face_token: str | None = None  # send it with check-in or check-out (valid for 2 minutes)
    message: str


class EnrolmentRow(BaseModel):
    employee_id: uuid.UUID
    employee_code: str
    employee_name: str
    branch_name: str
    face_mode: str
    enrolled: bool
    enrolled_at: datetime | None


class PunchOut(BaseModel):
    recognised: bool
    message: str
    employee_name: str | None = None
    action: str | None = None  # check_in | check_out
    time_local: str | None = None


def _employee(user: User) -> Employee:
    return att.own_employee(user)


@router.get("/me", response_model=FaceStatus, summary="Is my face enrolled, and what does my branch require?")
def my_status(user: SelfUser, db: DbSession) -> FaceStatus:
    employee = _employee(user)
    profile = face_service.profile_for(db, employee.id)
    return FaceStatus(enrolled=profile is not None, enrolled_at=profile.updated_at if profile else None, face_mode=employee.branch.face_mode)


@router.post("/challenge", response_model=ChallengeOut, summary="Get a one-time liveness challenge (blink, turn your head ...)")
def challenge(user: SelfUser, db: DbSession) -> ChallengeOut:
    item = face_service.new_challenge(db, _employee(user))
    db.commit()
    return ChallengeOut(challenge_id=item.id, action=item.action, expires_in=face_service.CHALLENGE_SECONDS)


@router.post("/enrol", response_model=FaceStatus, summary="Enrol my face: send the frames taken during the challenge")
def enrol(body: CaptureIn, user: SelfUser, request: Request, db: DbSession) -> FaceStatus:
    employee = _employee(user)
    profile = face_service.enrol(db, employee, body.frames, body.challenge_id, user, request)
    db.commit()
    return FaceStatus(enrolled=True, enrolled_at=profile.updated_at, face_mode=employee.branch.face_mode)


@router.post("/verify", response_model=VerifyOut, summary="Check that the person at the camera is me")
def verify(body: CaptureIn, user: SelfUser, request: Request, db: DbSession) -> VerifyOut:
    employee = _employee(user)
    matched, _, token = face_service.verify(db, employee, body.frames, body.challenge_id, request)
    db.commit()
    if matched:
        return VerifyOut(matched=True, face_token=token, message="Face matched.")
    return VerifyOut(matched=False, message="The face did not match your account. HR has been told.")


# ---------------------------------------------------------------- HR


@router.get("/enrolment", response_model=list[EnrolmentRow], summary="Who has enrolled a face (HR and managers)")
def enrolment(user: Annotated[User, Depends(require(P.EMPLOYEES_VIEW))], db: DbSession) -> list[EnrolmentRow]:
    rows = db.execute(limit_to_scope(select(Employee).where(Employee.status != "inactive"), user).order_by(Employee.full_name)).scalars().all()
    profiles = {p.employee_id: p for p in db.scalars(select(FaceProfile))}
    return [
        EnrolmentRow(
            employee_id=e.id, employee_code=e.employee_code, employee_name=e.full_name, branch_name=e.branch.name,
            face_mode=e.branch.face_mode, enrolled=e.id in profiles, enrolled_at=profiles[e.id].updated_at if e.id in profiles else None,
        )
        for e in rows
    ]


@router.delete("/{employee_id}", status_code=204, summary="HR resets an employee's face so they can enrol again")
def reset(employee_id: uuid.UUID, user: Annotated[User, Depends(require(P.EMPLOYEES_MANAGE))], request: Request, db: DbSession) -> None:
    employee = employee_in_scope(db, user, employee_id)
    face_service.reset(db, employee, user, request)
    db.commit()


# ---------------------------------------------------------------- kiosk


@router.post("/kiosk/challenge", response_model=ChallengeOut, summary="Kiosk: a liveness challenge for whoever steps up")
def kiosk_challenge(user: Manager, db: DbSession) -> ChallengeOut:
    item = face_service.new_challenge(db, None)
    db.commit()
    return ChallengeOut(challenge_id=item.id, action=item.action, expires_in=face_service.CHALLENGE_SECONDS)


@router.post("/kiosk/punch", response_model=PunchOut, summary="Kiosk: recognise the person and check them in, or out if already in")
def kiosk_punch(body: CaptureIn, user: Manager, request: Request, db: DbSession) -> PunchOut:
    employee, _ = face_service.identify(db, body.frames, body.challenge_id, allowed_branch_ids(user), request)
    if employee is None:
        db.commit()
        return PunchOut(recognised=False, message="Face not recognised. Try again or use the button on your phone.")
    ip = audit.client_ip(request)
    record = att.get_record(db, employee.id, att.today_local())
    if record is None or record.check_in_at is None:
        result = att.check_in(db, None, True, ip, employee=employee, proven=True)
        action, at = "check_in", result.check_in_at
    elif record.check_out_at is None:
        result = att.check_out(db, None, ip, employee=employee, proven=True)
        action, at = "check_out", result.check_out_at
    else:
        db.commit()
        return PunchOut(recognised=True, employee_name=employee.full_name, message=f"{employee.full_name}, you have already checked out today.")
    audit.record(db, f"face_{action}", user=user, entity="employee", entity_id=employee.id, details={"kiosk": True}, request=request)
    db.commit()
    if action == "check_in":
        late = result.late_minutes or 0
        message = f"Welcome, {employee.full_name}." + (f" You are {late} minutes late today." if late > 0 else " You are on time.")
    else:
        minutes = int((result.check_out_at - result.check_in_at).total_seconds() // 60) if result.check_in_at and result.check_out_at else 0
        message = f"Goodbye, {employee.full_name}." + (f" You worked {minutes // 60} h {minutes % 60} min today." if minutes > 0 else "")
    return PunchOut(recognised=True, employee_name=employee.full_name, action=action, time_local=att.local_hhmm(at), message=message)

