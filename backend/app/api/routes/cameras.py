"""Cameras, zones and seat assignment (CAMR-01, CAMR-02, CAMR-05, CAMR-08).

Super Admin manages cameras. The Branch Manager can view the cameras of their own branch.
"""

import ipaddress
import socket
import uuid
from datetime import timedelta
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, allowed_branch_ids, ensure_branch_access, require
from app.core.permissions import P
from app.core.security import decrypt_value, encrypt_value
from app.core.timeutil import utcnow
from app.models import Branch, Camera, CameraSnapshot, Employee, User, Zone
from app.schemas.camera import (
    CameraCreate,
    CameraOut,
    CameraUpdate,
    ConnectionTest,
    ZoneCreate,
    ZoneOut,
    ZoneUpdate,
    mask_stream_url,
)
from app.services import audit, camera_health

router = APIRouter(prefix="/cameras", tags=["Cameras"])

Viewer = Depends(require(P.CAMERAS_VIEW, P.CAMERAS_MANAGE))
Manager = Annotated[User, Depends(require(P.CAMERAS_MANAGE))]


def _out(camera: Camera, *, zones: bool = True) -> CameraOut:
    out = CameraOut.model_validate(camera)
    out.stream_url = mask_stream_url(decrypt_value(camera.stream_url_encrypted))
    out.zone_count = len(camera.zones)
    if not zones:
        out.zones = []
    return out


def _get(db: Session, camera_id: uuid.UUID) -> Camera:
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Camera not found.")
    return camera


def _get_zone(db: Session, zone_id: uuid.UUID) -> Zone:
    zone = db.get(Zone, zone_id)
    if zone is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Zone not found.")
    return zone


def tcp_probe(host: str, port: int, timeout: float = 3.0) -> tuple[bool, str]:
    """Connection test: can this server open a TCP connection to the camera? (Does not decode video.)"""
    try:
        for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_link_local or ip.is_unspecified or ip.is_multicast:
                return False, "This address is not allowed."
        with socket.create_connection((host, port), timeout=timeout):
            return True, f"Reached {host}:{port}."
    except socket.gaierror:
        return False, "The host name could not be found."
    except OSError as exc:
        return False, f"Could not connect to {host}:{port} ({exc.__class__.__name__})."


def is_lan_host(host: str) -> bool:
    """An address that only exists inside an office network (private or loopback IP, or a plain/.local name)."""
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback
    except ValueError:
        return "." not in host or host.lower().endswith((".local", ".lan", ".home", ".internal"))


LAN_NOTE = (
    "The server could not reach this camera. In the cloud setup this is normal for an office camera: the AI program in the office reads it. "
    "Run python -m dempo_ai.check there. On an office server, check the address."
)


@router.get("", response_model=list[CameraOut], dependencies=[Viewer], summary="List cameras the user may see")
def list_cameras(user: CurrentUser, db: DbSession, branch_id: uuid.UUID | None = None) -> list[CameraOut]:
    query = select(Camera).order_by(Camera.name)
    allowed = allowed_branch_ids(user)
    if allowed is not None:
        query = query.where(Camera.branch_id.in_(allowed))
    if branch_id:
        query = query.where(Camera.branch_id == branch_id)
    cameras = list(db.scalars(query))
    if camera_health.refresh_all(db, cameras):  # CAMR-03: statuses are current whenever cameras are read
        db.commit()
    return [_out(c, zones=False) for c in cameras]


@router.post("", response_model=CameraOut, status_code=status.HTTP_201_CREATED, summary="Register a camera (CAMR-01)")
def create_camera(body: CameraCreate, actor: Manager, request: Request, db: DbSession) -> CameraOut:
    if db.get(Branch, body.branch_id) is None:
        raise HTTPException(422, "Branch does not exist.")
    camera = Camera(
        branch_id=body.branch_id, name=body.name, source_type=body.source_type, simulated_source=body.simulated_source,
        stream_url_encrypted=encrypt_value(body.stream_url), frame_interval_seconds=body.frame_interval_seconds,
    )
    db.add(camera)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "This branch already has a camera with that name.") from exc
    audit.record(
        db, "camera_created", user=actor, entity="camera", entity_id=camera.id,
        details={"name": camera.name, "type": camera.source_type}, request=request,
    )
    db.commit()
    db.refresh(camera)
    return _out(camera)


@router.get("/{camera_id}", response_model=CameraOut, dependencies=[Viewer], summary="A camera with its zones")
def get_camera(camera_id: uuid.UUID, user: CurrentUser, db: DbSession) -> CameraOut:
    camera = _get(db, camera_id)
    ensure_branch_access(user, camera.branch_id)
    if camera_health.refresh(db, camera):
        db.commit()
    return _out(camera)


@router.patch("/{camera_id}", response_model=CameraOut, summary="Edit a camera: name, address, frame interval (CAMR-05)")
def update_camera(camera_id: uuid.UUID, body: CameraUpdate, actor: Manager, request: Request, db: DbSession) -> CameraOut:
    camera = _get(db, camera_id)
    changes = body.model_dump(exclude_unset=True)
    if "stream_url" in changes:
        if camera.source_type != "rtsp":
            raise HTTPException(422, "Only IP cameras have a stream address.")
        camera.stream_url_encrypted = encrypt_value(changes.pop("stream_url"))
        changes["stream_url"] = "***"  # only for the audit field list
    if "simulated_source" in changes and camera.source_type != "simulated":
        raise HTTPException(422, "Only simulated cameras have a video file.")
    for field, value in changes.items():
        if field != "stream_url":
            setattr(camera, field, value)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "This branch already has a camera with that name.") from exc
    audit.record(
        db, "camera_updated", user=actor, entity="camera", entity_id=camera.id, details={"fields": sorted(changes)}, request=request
    )
    db.commit()
    db.refresh(camera)
    return _out(camera)


@router.delete("/{camera_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a camera and its zones")
def delete_camera(camera_id: uuid.UUID, actor: Manager, request: Request, db: DbSession) -> None:
    camera = _get(db, camera_id)
    audit.record(db, "camera_deleted", user=actor, entity="camera", entity_id=camera.id, details={"name": camera.name}, request=request)
    db.delete(camera)
    db.commit()


SNAPSHOT_HOURS = 24


@router.post("/{camera_id}/snapshot/request", status_code=status.HTTP_202_ACCEPTED, summary="Ask the AI program for one picture to draw zones on")
def request_snapshot(camera_id: uuid.UUID, actor: Manager, request: Request, db: DbSession) -> dict:
    camera = _get(db, camera_id)
    if camera.source_type != "rtsp":
        raise HTTPException(status.HTTP_409_CONFLICT, "Only IP cameras need this.")
    camera.snapshot_requested_at = utcnow()
    audit.record(db, "camera_snapshot_requested", user=actor, entity="camera", entity_id=camera.id, request=request)
    db.commit()
    return {"requested": True, "message": "Asked. The AI program in the office sends the picture within about 30 seconds."}


@router.get("/{camera_id}/snapshot", dependencies=[Viewer], summary="The one picture used for drawing zones (kept 24 hours)")
def get_snapshot(camera_id: uuid.UUID, db: DbSession) -> Response:
    shot = db.scalar(select(CameraSnapshot).where(CameraSnapshot.camera_id == camera_id))
    if shot is not None and utcnow() - shot.taken_at > timedelta(hours=SNAPSHOT_HOURS):
        db.delete(shot)
        db.commit()
        shot = None
    if shot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No picture yet.")
    return Response(shot.image, media_type="image/jpeg", headers={"Cache-Control": "no-store", "X-Taken-At": shot.taken_at.isoformat() + "Z"})


@router.delete("/{camera_id}/snapshot", status_code=status.HTTP_204_NO_CONTENT, summary="Delete the zone-drawing picture now")
def delete_snapshot(camera_id: uuid.UUID, actor: Manager, request: Request, db: DbSession) -> None:
    camera = _get(db, camera_id)
    db.execute(delete(CameraSnapshot).where(CameraSnapshot.camera_id == camera.id))
    camera.snapshot_requested_at = None
    audit.record(db, "camera_snapshot_deleted", user=actor, entity="camera", entity_id=camera.id, request=request)
    db.commit()


@router.post("/{camera_id}/test", response_model=ConnectionTest, summary="Connection test: success or failure (CAMR-01)")
def test_camera(camera_id: uuid.UUID, actor: Manager, request: Request, db: DbSession) -> ConnectionTest:
    camera = _get(db, camera_id)
    if camera.source_type == "simulated":
        ok, message = True, f"Simulated camera: the video '{camera.simulated_source}' is played in a loop by the AI service."
    else:
        parts = urlsplit(decrypt_value(camera.stream_url_encrypted) or "")
        if not parts.hostname:
            ok, message = False, "The stream address has no host."
        else:
            ok, message = tcp_probe(parts.hostname, parts.port or 554)
            if not ok and is_lan_host(parts.hostname):
                message = LAN_NOTE  # an office-only address: failing here says nothing about the camera, so the status stays as it was
                camera.last_test_at, camera.last_test_message = utcnow(), message[:255]
                audit.record(db, "camera_tested", user=actor, entity="camera", entity_id=camera.id, details={"ok": False, "lan": True}, request=request)
                db.commit()
                return ConnectionTest(ok=False, message=message, status=camera.status)
    camera.status = "online" if ok else "offline"
    camera.last_test_at = utcnow()
    camera.last_test_message = message[:255]
    if ok:
        camera.last_seen_at = camera.last_test_at
    audit.record(db, "camera_tested", user=actor, entity="camera", entity_id=camera.id, details={"ok": ok}, request=request)
    db.commit()
    return ConnectionTest(ok=ok, message=message, status=camera.status)


# ---------------------------------------------------------------- zones and seats


def _check_seat(db: Session, camera: Camera, zone_type: str, employee_id: uuid.UUID | None, current: Zone | None) -> None:
    """CAMR-08: a seat has one employee and an employee has one seat; the employee works in the camera's branch."""
    if employee_id is None:
        return
    if zone_type != "work_seat":
        raise HTTPException(422, "Only work-seat zones can have an employee.")
    employee = db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(422, "Employee does not exist.")
    if employee.branch_id != camera.branch_id:
        raise HTTPException(422, "The employee belongs to another branch.")
    if current is not None and current.employee_id not in (None, employee_id):
        raise HTTPException(status.HTTP_409_CONFLICT, "This seat is already assigned to another employee. Remove them first.")
    other = db.scalar(select(Zone).where(Zone.employee_id == employee_id, Zone.id != (current.id if current else uuid.uuid4())))
    if other is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, f"{employee.full_name} already has a seat zone ({other.name}).")


@router.get("/{camera_id}/zones", response_model=list[ZoneOut], dependencies=[Viewer], summary="Zones of a camera")
def list_zones(camera_id: uuid.UUID, user: CurrentUser, db: DbSession) -> list[ZoneOut]:
    camera = _get(db, camera_id)
    ensure_branch_access(user, camera.branch_id)
    return [ZoneOut.model_validate(z) for z in camera.zones]


@router.post("/{camera_id}/zones", response_model=ZoneOut, status_code=status.HTTP_201_CREATED, summary="Add a zone (CAMR-02)")
def create_zone(camera_id: uuid.UUID, body: ZoneCreate, actor: Manager, request: Request, db: DbSession) -> ZoneOut:
    camera = _get(db, camera_id)
    _check_seat(db, camera, body.zone_type, body.employee_id, None)
    zone = Zone(camera_id=camera.id, **body.model_dump())
    db.add(zone)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "This camera already has a zone with that name.") from exc
    audit.record(
        db, "zone_created", user=actor, entity="zone", entity_id=zone.id,
        details={"camera": camera.name, "name": zone.name, "type": zone.zone_type}, request=request,
    )
    db.commit()
    db.refresh(zone)
    return ZoneOut.model_validate(zone)


@router.patch("/zones/{zone_id}", response_model=ZoneOut, summary="Edit a zone or assign / remove its employee (CAMR-08)")
def update_zone(zone_id: uuid.UUID, body: ZoneUpdate, actor: Manager, request: Request, db: DbSession) -> ZoneOut:
    zone = _get_zone(db, zone_id)
    changes = body.model_dump(exclude_unset=True)
    new_type = changes.get("zone_type", zone.zone_type)
    new_employee = changes.get("employee_id", zone.employee_id)  # an explicit null removes the employee
    _check_seat(db, zone.camera, new_type, new_employee, zone)
    for field, value in changes.items():
        setattr(zone, field, value)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "This camera already has a zone with that name.") from exc
    audit.record(db, "zone_updated", user=actor, entity="zone", entity_id=zone.id, details={"fields": sorted(changes)}, request=request)
    db.commit()
    db.refresh(zone)
    return ZoneOut.model_validate(zone)


@router.delete("/zones/{zone_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a zone")
def delete_zone(zone_id: uuid.UUID, actor: Manager, request: Request, db: DbSession) -> None:
    zone = _get_zone(db, zone_id)
    audit.record(db, "zone_deleted", user=actor, entity="zone", entity_id=zone.id, details={"name": zone.name}, request=request)
    db.delete(zone)
    db.commit()
