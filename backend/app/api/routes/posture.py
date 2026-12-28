"""Posture events from the AI service (POST-06) and a viewer for them.

The AI service signs in with a service token (AI_SERVICE_TOKEN). The employee of an event comes from its seat zone.
No result is stored for an employee who has not accepted the monitoring notice (AUTH-11). No image is ever received
or stored (POST-07). Seat-zone results also drive automatic attendance and breaks (ATND-02, ATND-05) and show the
camera is working (CAMR-03).
"""

import hmac
import uuid
from datetime import datetime, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, allowed_branch_ids, require, user_scope
from app.core.config import settings
from app.core.permissions import P, Scope
from app.core.security import decrypt_value
from app.core.timeutil import utcnow
from app.models import Camera, CameraSnapshot, Employee, PostureEvent, ThresholdProfile, User, Zone
from app.schemas.common import Page
from app.schemas.posture import AiCamera, AiProfile, AiZone, IngestResult, PostureEventBatch, PostureEventOut, WebcamBatch
from app.services import alerts, camera_health
from app.services import attendance_service as att
from app.services import threshold_profiles as tp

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
    latest: dict[uuid.UUID, datetime] = {}  # newest per-minute result per employee, for the alert rules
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
            if event.kind == "minute" and captured > latest.get(employee.id, datetime.min):
                latest[employee.id] = captured
    cache: dict = {}
    for captured, employee, present in sorted(detections, key=lambda d: d[0]):
        att.register_detection(db, employee, captured, present, cache)
    camera_health.refresh_all(db, [c for c in cameras.values() if c is not None])
    alerts.check_posture(db, latest)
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
    elif user_scope(user) == Scope.TEAM:  # a team lead sees the results of their team only
        from app.api.scope import led_team_member_ids

        query = query.where(PostureEvent.employee_id.in_(led_team_member_ids(user)))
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



# ---------------------------------------------------------------- what the AI service runs


def snapshot_wanted(db, camera) -> bool:
    """A picture was asked for in the last 10 minutes and has not been delivered yet."""
    asked = camera.snapshot_requested_at
    if asked is None or utcnow() - asked > timedelta(minutes=10):
        return False
    taken = db.scalar(select(CameraSnapshot.taken_at).where(CameraSnapshot.camera_id == camera.id))
    return taken is None or taken < asked


@router.get("/ai/cameras", response_model=list[AiCamera], dependencies=[Depends(service_token)], summary="AI service: the cameras to run, with their zones")
def cameras_for_ai(db: DbSession) -> list[AiCamera]:
    rows = db.scalars(select(Camera).where(Camera.is_active.is_(True), Camera.source_type != "webcam").order_by(Camera.name)).unique()
    tp.ensure_starting_profiles(db)
    profiles = list(db.scalars(select(ThresholdProfile)))

    def profile(zone) -> AiProfile | None:
        if zone.employee_id is None or zone.zone_type != "work_seat":
            return None
        p = tp.profile_for(db, db.get(Employee, zone.employee_id), profiles)
        return AiProfile.model_validate(p, from_attributes=True)

    out = [
        AiCamera(
            id=c.id, name=c.name, branch_id=c.branch_id, source_type=c.source_type, stream_url=decrypt_value(c.stream_url_encrypted),
            simulated_source=c.simulated_source, frame_interval_seconds=c.frame_interval_seconds,
            snapshot_requested=snapshot_wanted(db, c),
            zones=[AiZone(id=z.id, name=z.name, zone_type=z.zone_type, polygon=z.polygon, has_employee=z.employee_id is not None,
                          profile=profile(z)) for z in c.zones],
        )
        for c in rows
    ]
    db.commit()  # keeps the starting profiles if they were just made
    return out


# ---------------------------------------------------------------- browser webcam mode


WEBCAM_NAME = "Browser webcams"


def _webcam_camera(db, branch_id: uuid.UUID) -> Camera:
    camera = db.scalar(select(Camera).where(Camera.branch_id == branch_id, Camera.source_type == "webcam"))
    if camera is None:
        camera = Camera(branch_id=branch_id, name=WEBCAM_NAME, source_type="webcam", frame_interval_seconds=1, is_active=True, status="online")
        db.add(camera)
        db.flush()
    return camera


@router.post(
    "/monitoring/webcam-events", response_model=IngestResult, summary="Browser webcam mode: my own device sends its per-minute results",
)
def webcam_events(body: WebcamBatch, user: Annotated[User, Depends(require(P.MONITORING_SELF))], db: DbSession) -> IngestResult:
    """The pose is worked out in the browser; only these numbers arrive, never an image (POST-07). They count as the
    employee's own results, like a seat zone, so they feed the same attendance and activity logic."""
    employee = user.employee
    if employee is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Your account is not linked to an employee record. Ask HR.")
    if user.monitoring_accepted_at is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Accept the monitoring notice first.")
    camera = _webcam_camera(db, employee.branch_id)
    now = utcnow()
    detections = []
    for event in body.events:
        captured = min(att.to_utc(event.captured_at) if event.captured_at else now, now)
        db.add(PostureEvent(
            employee_id=employee.id, camera_id=camera.id, zone_id=None, kind=event.kind, posture=event.posture, activity=event.activity,
            confidence=event.confidence, torso_lean_deg=event.torso_lean_deg, neck_forward_ratio=event.neck_forward_ratio,
            reasons=event.reasons, captured_at=captured,
        ))
        detections.append((captured, event.activity != "absent"))
    camera_health.frames_seen(camera, max(c for c, _ in detections))
    cache: dict = {}
    for captured, present in sorted(detections):
        att.register_detection(db, employee, captured, present, cache)
    db.commit()
    return IngestResult(stored=len(detections), skipped_no_consent=0, skipped_unknown=0, camera_status=camera.status)
