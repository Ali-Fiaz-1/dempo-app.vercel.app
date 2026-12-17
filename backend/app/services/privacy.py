"""One person's data: download everything we hold about them, and erase them when they leave.

Download (subject access): a JSON file with the employee record (the CNIC in clear, because it is theirs), attendance, leave, correction and swap
requests, roster, tasks, scores, alerts, suggestions, posture events (at most the newest 5000, with the true count), documents (names, not files),
screen-view sessions, notifications and the audit entries they caused. Face codes and password data are never exported.

Erase: only for a person who is already deactivated. Personal data is removed or replaced (name, email, phone, CNIC, address, birth date, photo,
documents, face code, posture events, alerts, suggestions, notifications, sign-in data). Attendance, leave days and daily scores stay, tied to
"Former employee EMPxxx", because payroll and branch statistics need them. The audit log stays too (it is the record of who did what); the
person's email in it is replaced.
"""

import json
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum
from typing import Any

from fastapi import HTTPException, Request, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.security import decrypt_value
from app.core.timeutil import utcnow
from app.models import (
    Alert,
    Attendance,
    AuditLog,
    ChatMessage,
    CorrectionRequest,
    DailyScore,
    Document,
    Employee,
    FaceChallenge,
    FaceProfile,
    GameScore,
    LeaveRequest,
    Notification,
    PostureEvent,
    PushSubscription,
    RefreshToken,
    RosterEntry,
    Suggestion,
    SwapRequest,
    Task,
    User,
    ViewSession,
)
from app.services import audit, mfa_service, photos

POSTURE_LIMIT = 5000
AUDIT_LIMIT = 2000
SKIP = {"password_hash", "content", "encoding_encrypted", "totp_secret_encrypted", "totp_recovery", "totp_last_step", "token_version"}


def _plain(value: Any) -> Any:
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, (Decimal, Enum)):
        return str(value)
    if isinstance(value, bytes):
        return None
    return str(value) if value.__class__.__name__ == "UUID" else value


def row(obj) -> dict:
    """All plain columns of a row, except secrets and file bytes."""
    out = {}
    for column in obj.__table__.columns:
        if column.name in SKIP or column.name.endswith("_encrypted"):
            continue
        out[column.name] = _plain(getattr(obj, column.name))
    return out


def export_employee(db: Session, employee: Employee) -> dict:
    user = employee.user
    eid = employee.id

    def rows(model, *where, order=None, limit=None):
        query = select(model).where(*where)
        if order is not None:
            query = query.order_by(order)
        if limit:
            query = query.limit(limit)
        return [row(r) for r in db.scalars(query).unique()]

    profile = row(employee)
    profile["cnic"] = decrypt_value(employee.cnic_encrypted)
    profile["branch"] = employee.branch.name if employee.branch else None
    profile["department"] = employee.department.name if employee.department else None
    profile["shift"] = employee.shift.name if employee.shift else None
    posture_total = db.scalar(select(func.count()).select_from(PostureEvent).where(PostureEvent.employee_id == eid)) or 0
    data = {
        "exported_at": utcnow().isoformat(),
        "note": "Everything DEMPO holds about this person. Face codes and password data are not included.",
        "employee": profile,
        "account": (
            {
                "email": user.email,
                "full_name": user.full_name,
                "phone": user.phone,
                "role": user.role.name if user.role else None,
                "last_login_at": _plain(user.last_login_at),
                "two_step_sign_in": user.totp_enabled_at is not None,
            }
            if user
            else None
        ),
        "face_enrolled": db.scalar(select(FaceProfile.id).where(FaceProfile.employee_id == eid)) is not None,
        "attendance": rows(Attendance, Attendance.employee_id == eid, order=Attendance.work_date),
        "leave_requests": rows(LeaveRequest, LeaveRequest.employee_id == eid, order=LeaveRequest.start_date),
        "correction_requests": rows(CorrectionRequest, CorrectionRequest.employee_id == eid, order=CorrectionRequest.work_date),
        "roster": rows(RosterEntry, RosterEntry.employee_id == eid, order=RosterEntry.work_date),
        "shift_swaps": rows(SwapRequest, or_(SwapRequest.requester_id == eid, SwapRequest.partner_id == eid), order=SwapRequest.work_date),
        "tasks": rows(Task, Task.assignee_id == eid, order=Task.due_at),
        "daily_scores": rows(DailyScore, DailyScore.employee_id == eid, order=DailyScore.work_date),
        "alerts": rows(Alert, Alert.employee_id == eid, order=Alert.triggered_at),
        "suggestions": rows(Suggestion, Suggestion.employee_id == eid),
        "posture_events": {
            "total": posture_total,
            "newest": rows(PostureEvent, PostureEvent.employee_id == eid, order=PostureEvent.captured_at.desc(), limit=POSTURE_LIMIT),
        },
        "documents": [
            {k: v for k, v in row(d).items() if k != "uploaded_by_id"} for d in db.scalars(select(Document).where(Document.employee_id == eid)).unique()
        ],
        "screen_view_sessions": rows(ViewSession, ViewSession.employee_id == eid),
    }
    if user:
        data["notifications"] = rows(Notification, Notification.user_id == user.id, order=Notification.created_at)
        data["chat_messages_sent"] = rows(ChatMessage, ChatMessage.sender_id == user.id, order=ChatMessage.created_at)
        data["game_scores"] = rows(GameScore, GameScore.user_id == user.id)
        data["audit_entries"] = rows(AuditLog, AuditLog.user_id == user.id, order=AuditLog.created_at.desc(), limit=AUDIT_LIMIT)
    return data


def to_json(data: dict) -> bytes:
    return json.dumps(data, indent=2, ensure_ascii=False, default=str).encode("utf-8")


def erase_employee(db: Session, employee: Employee, actor: User, request: Request | None) -> None:
    if employee.status != "inactive":
        raise HTTPException(status.HTTP_409_CONFLICT, "Deactivate this employee first. Only a person who has left can be erased.")
    user = employee.user
    if user is not None and user.role is not None and user.role.key == "super_admin":
        raise HTTPException(status.HTTP_409_CONFLICT, "A Super Admin account cannot be erased here.")
    eid, code = employee.id, employee.employee_code

    photos.discard(db, employee.photo_url)
    for model in (Document, FaceProfile, FaceChallenge, RosterEntry, CorrectionRequest, Suggestion, Alert, PostureEvent):
        db.execute(delete(model).where(model.employee_id == eid))
    db.execute(delete(SwapRequest).where(or_(SwapRequest.requester_id == eid, SwapRequest.partner_id == eid)))
    db.execute(delete(ViewSession).where(ViewSession.employee_id == eid))
    for leave in db.scalars(select(LeaveRequest).where(LeaveRequest.employee_id == eid)):
        leave.reason = None
        leave.decision_comment = None
    employee.full_name = f"Former employee {code}"
    employee.email = f"erased-{code.lower()}@erased.invalid"
    employee.phone = employee.gender = employee.date_of_birth = employee.cnic_encrypted = employee.address = employee.position = None
    employee.photo_url = None

    if user is not None:
        photos.discard(db, user.avatar_url)
        db.execute(delete(Notification).where(Notification.user_id == user.id))
        db.execute(delete(ChatMessage).where(or_(ChatMessage.sender_id == user.id, ChatMessage.recipient_id == user.id)))
        db.execute(delete(GameScore).where(GameScore.user_id == user.id))
        user.nickname = None
        db.execute(delete(PushSubscription).where(PushSubscription.user_id == user.id))
        db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))
        for entry in db.scalars(select(AuditLog).where(AuditLog.user_id == user.id)):
            entry.actor_email = f"erased-{code.lower()}@erased.invalid"
        mfa_service.clear(user)
        user.full_name = employee.full_name
        user.email = employee.email
        user.phone = user.avatar_url = user.password_hash = None
        user.is_active = False
        user.token_version += 1
    audit.record(db, "employee_erased", user=actor, entity="employee", entity_id=eid, details={"employee_code": code}, request=request)
