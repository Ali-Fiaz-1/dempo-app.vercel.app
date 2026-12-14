"""Posture events from the AI service (POST-06) and a viewer for them.

The AI service signs in with a service token (AI_SERVICE_TOKEN). The employee of an event comes from its seat zone.
No result is stored for an employee who has not accepted the monitoring notice (AUTH-11). No image is ever received
or stored (POST-07). Seat-zone results also drive automatic attendance and breaks (ATND-02, ATND-05) and show the
camera is working (CAMR-03).
"""

import hmac
import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, allowed_branch_ids, require, user_scope
from app.core.config import settings
from app.core.permissions import P, Scope
from app.core.timeutil import utcnow
from app.models import Camera, Employee, PostureEvent, Zone
from app.schemas.common import Page
from app.schemas.posture import IngestResult, PostureEventBatch, PostureEventOut
from app.services import attendance_service as att
from app.services import camera_health

router = APIRouter(tags=["Posture events"])


def service_token(authorization: Annotated[str | None, Header()] = None) -> None:
    if not settings.ai_service_token:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Receiving AI events is not configured (AI_SERVICE_TOKEN).")
    expected = f"Bearer {settings.ai_service_token}"
    if authorization is None or not hmac.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid service token.")


@router.post("/ai/posture-events", response_model=IngestResult, dependencies=[Depends(service_token)], summary="AI service: send posture events (POST-06)")
def ingest(body: PostureEventBatch, db: DbSession) -> IngestResult:
    cameras: dict[uuid.UUID, Camera | None] = {}
    stored = no_consent = unknown = 0
    now = utcnow()
    detections: list[tuple] = []  # (time, employee, present) for automatic attendance
    for event in body.events:
        if event.camera_id not in cameras:
            cameras[event.camera_id] = db.get(Camera, event.camera_id)
        camera = cameras[event.camera_id]
        if camera is None:
            unknown += 1
            continue
        employee: Employee | None = None
        if event.zone_id is not None:
            zone = db.get(Zone, event.zone_id)
            if zone is None or zone.camera_id != camera.id:
                unknown += 1
                continue
            employee = zone.employee
        if employee is not None and (employee.user is None or employee.user.monitoring_accepted_at is None):
            no_consent += 1  # AUTH-11: nothing is recorded until the employee accepts the notice
            continue
        captured = min(att.to_utc(event.captured_at) if event.captured_at else now, now)
        db.add(PostureEvent(
            employee_id=employee.id if employee else None, camera_id=camera.id, zone_id=event.zone_id, kind=event.kind,
            posture=event.posture, activity=event.activity, confidence=event.confidence, torso_lean_deg=event.torso_lean_deg,
            neck_forward_ratio=event.neck_forward_ratio, reasons=event.reasons, captured_at=captured,
        ))
        stored += 1
        camera_health.frames_seen(camera, captured)  # the camera just proved it is working
        if employee is not None:
            detections.append((captured, employee, event.activity != "absent"))
    cache: dict = {}
    for captured, employee, present in sorted(detections, key=lambda d: d[0]):
        att.register_detection(db, employee, captured, present, cache)
    camera_health.refresh_all(db, [c for c in cameras.values() if c is not None])
    db.commit()
    first = next(iter(cameras.values()), None)
    return IngestResult(stored=stored, skipped_no_consent=no_consent, skipped_unknown=unknown, camera_status=first.status if first else "unknown")


@router.get(
    "/posture-events", response_model=Page[PostureEventOut],
    dependencies=[Depends(require(P.MONITORING_VIEW, P.MONITORING_SELF))], summary="Stored posture events",
)
def list_events(
    user: CurrentUser,
    db: DbSession,
    employee_id: uuid.UUID | None = None,
    camera_id: uuid.UUID | None = None,
    kind: Literal["change", "minute"] | None = None,
    date_from: Annotated[datetime | None, Query(alias="from")] = None,
    date_to: Annotated[datetime | None, Query(alias="to")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> Page[PostureEventOut]:
    query = select(PostureEvent)
    if user_scope(user) == Scope.SELF:  # employees see only their own results (privacy)
        query = query.join(Employee, PostureEvent.employee_id == Employee.id).where(Employee.user_id == user.id)
    else:
        allowed = allowed_branch_ids(user)
        if allowed is not None:
            query = query.join(Camera, PostureEvent.camera_id == Camera.id).where(Camera.branch_id.in_(allowed))
    if employee_id:
        query = query.where(PostureEvent.employee_id == employee_id)
    if camera_id:
        query = query.where(PostureEvent.camera_id == camera_id)
    if kind:
        query = query.where(PostureEvent.kind == kind)
    if date_from:
        query = query.where(PostureEvent.captured_at >= att.to_utc(date_from))
    if date_to:
        query = query.where(PostureEvent.captured_at <= att.to_utc(date_to))
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    rows = db.scalars(query.order_by(PostureEvent.captured_at.desc()).offset((page - 1) * page_size).limit(page_size))
    return Page(items=[PostureEventOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size)

