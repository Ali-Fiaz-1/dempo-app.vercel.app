"""Camera health (CAMR-03), live camera view with a log of every view (CAMR-07), and entry/exit headcount (ATND-06).

Machine endpoints (/ai/...) use the AI service token, like the posture events.
"""

import base64
import binascii
import uuid
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, allowed_branch_ids, ensure_branch_access, require
from app.api.routes.posture import service_token
from app.core.config import settings
from app.core.permissions import P
from app.models import Branch, Camera, CameraSnapshot, CameraViewLog, User, Zone, ZoneCount
from app.schemas.camera_live import (
    BranchHeadcount,
    CameraHealth,
    Headcount,
    HeartbeatBatch,
    HeartbeatResult,
    LiveViewOut,
    ViewLogOut,
    ZoneAlertIn,
    ZoneAlertResult,
    ZoneCountBatch,
    ZoneCountResult,
    ZoneHeadcount,
)
from app.schemas.common import Page
from app.services import alerts, audit, camera_health
from app.services import attendance_service as att

router = APIRouter(tags=["Camera health, live view and headcount"])

Watcher = Annotated[User, Depends(require(P.MONITORING_VIEW))]


def _health(camera: Camera) -> CameraHealth:
    return CameraHealth(
        camera_id=camera.id, name=camera.name, status=camera.status, last_seen_at=camera.last_seen_at, last_fps=camera.last_fps,
        expected_fps=round(camera_health.expected_fps(camera), 3), status_changed_at=camera.status_changed_at,
    )


def _now_or(value: datetime | None) -> datetime:
    now = att.utcnow()
    return min(att.to_utc(value), now) if value else now


# ---------------------------------------------------------------- from the AI service


@router.post("/ai/camera-heartbeat", response_model=HeartbeatResult, dependencies=[Depends(service_token)],
             summary="AI service: frames analysed per camera, every 30 to 60 s (CAMR-03)")
def camera_heartbeat(body: HeartbeatBatch, db: DbSession) -> HeartbeatResult:
    seen: dict[uuid.UUID, Camera] = {}
    unknown = 0
    for beat in body.heartbeats:
        camera = seen.get(beat.camera_id) or db.get(Camera, beat.camera_id)
        if camera is None:
            unknown += 1
            continue
        camera_health.heartbeat(camera, beat.frames_analysed, beat.period_seconds, _now_or(beat.captured_at))
        seen[camera.id] = camera
    camera_health.refresh_all(db, seen.values())
    db.commit()
    return HeartbeatResult(cameras=[_health(c) for c in seen.values()], unknown=unknown)


class SnapshotIn(BaseModel):
    camera_id: uuid.UUID
    image_base64: str = Field(min_length=100, max_length=600_000)


@router.post("/ai/camera-snapshot", dependencies=[Depends(service_token)], summary="AI service: one JPEG picture of a camera, only when it was asked for")
def camera_snapshot(body: SnapshotIn, db: DbSession) -> dict:
    camera = db.get(Camera, body.camera_id)
    if camera is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown camera.")
    if camera.snapshot_requested_at is None:  # never store a picture nobody asked for
        raise HTTPException(status.HTTP_409_CONFLICT, "No picture was asked for.")
    try:
        data = base64.b64decode(body.image_base64, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "The picture is not valid base64.") from exc
    if not data.startswith(b"\xff\xd8\xff") or len(data) > 450_000:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "The picture must be a JPEG of at most 450 KB.")
    shot = db.scalar(select(CameraSnapshot).where(CameraSnapshot.camera_id == camera.id))
    if shot is None:
        db.add(CameraSnapshot(camera_id=camera.id, image=data, taken_at=att.utcnow()))
    else:
        shot.image, shot.taken_at = data, att.utcnow()
    db.commit()
    return {"stored": True}


@router.post("/ai/zone-counts", response_model=ZoneCountResult, dependencies=[Depends(service_token)],
             summary="AI service: people entering and leaving through Entry/Exit zones (ATND-06)")
def zone_counts(body: ZoneCountBatch, db: DbSession) -> ZoneCountResult:
    stored = skipped = 0
    touched: dict[uuid.UUID, Camera] = {}
    for item in body.counts:
        zone = db.get(Zone, item.zone_id)
        if zone is None or zone.camera_id != item.camera_id or zone.zone_type != "entry_exit":
            skipped += 1
            continue
        at = _now_or(item.captured_at)
        db.add(ZoneCount(zone_id=zone.id, camera_id=zone.camera_id, branch_id=zone.camera.branch_id,
                         entered=item.entered, exited=item.exited, captured_at=at))
        camera_health.frames_seen(zone.camera, at)
        touched[zone.camera_id] = zone.camera
        stored += 1
    camera_health.refresh_all(db, touched.values())
    db.commit()
    return ZoneCountResult(stored=stored, skipped=skipped)


@router.post("/ai/zone-alerts", response_model=ZoneAlertResult, dependencies=[Depends(service_token)],
             summary="AI service: a person is inside a Restricted zone (ALRT-06)")
def zone_alert(body: ZoneAlertIn, db: DbSession) -> ZoneAlertResult:
    zone = db.get(Zone, body.zone_id)
    if zone is None or zone.camera_id != body.camera_id or zone.zone_type != "restricted":
        return ZoneAlertResult(raised=False)
    at = _now_or(body.captured_at)
    camera_health.frames_seen(zone.camera, at)
    raised = alerts.restricted_zone(db, zone.camera, zone, body.people, at)
    camera_health.refresh_all(db, [zone.camera])
    db.commit()
    return ZoneAlertResult(raised=raised)


# ---------------------------------------------------------------- health for people


@router.get("/camera-health", response_model=list[CameraHealth], dependencies=[Depends(require(P.CAMERAS_VIEW, P.CAMERAS_MANAGE))],
            summary="Health of the cameras I may see: Online, Degraded or Offline (CAMR-03)")
def camera_health_list(user: CurrentUser, db: DbSession, branch_id: uuid.UUID | None = None) -> list[CameraHealth]:
    query = select(Camera).order_by(Camera.name)
    allowed = allowed_branch_ids(user)
    if allowed is not None:
        query = query.where(Camera.branch_id.in_(allowed))
    if branch_id:
        query = query.where(Camera.branch_id == branch_id)
    cameras = list(db.scalars(query).unique())
    camera_health.refresh_all(db, cameras)
    db.commit()
    return [_health(c) for c in cameras]


# ---------------------------------------------------------------- live view (CAMR-07)


def _playback(camera: Camera) -> tuple[str, str | None, str | None]:
    if camera.source_type == "simulated":
        if settings.simulated_video_base_url and camera.simulated_source:
            return "simulated", f"{settings.simulated_video_base_url.rstrip('/')}/{quote(camera.simulated_source)}", None
        return "unavailable", None, "This is a simulated camera; its demo video is not published for the browser here."
    if settings.media_relay_url:
        return "relay", f"{settings.media_relay_url.rstrip('/')}/cam-{camera.id}/index.m3u8", None
    return "unavailable", None, "Live video needs the video relay server (MediaMTX). It is set up with the final server."


@router.post("/cameras/{camera_id}/live-view", response_model=LiveViewOut, status_code=status.HTTP_201_CREATED,
             summary="Start watching a camera live; every view is logged (CAMR-07)")
def start_live_view(camera_id: uuid.UUID, user: Watcher, request: Request, db: DbSession) -> LiveViewOut:
    camera = db.get(Camera, camera_id)
    if camera is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Camera not found.")
    ensure_branch_access(user, camera.branch_id)
    if not camera.is_active:
        raise HTTPException(status.HTTP_409_CONFLICT, "This camera is switched off.")
    mode, url, message = _playback(camera)
    view = CameraViewLog(camera_id=camera.id, user_id=user.id, started_at=att.utcnow(), ip_address=audit.client_ip(request))
    db.add(view)
    db.flush()
    audit.record(db, "camera_live_view", user=user, entity="camera", entity_id=camera.id, details={"name": camera.name, "mode": mode}, request=request)
    db.commit()
    return LiveViewOut(view_id=view.id, camera_id=camera.id, camera_name=camera.name, mode=mode, playback_url=url, message=message,
                       started_at=view.started_at)


@router.post("/cameras/{camera_id}/live-view/{view_id}/end", response_model=ViewLogOut, summary="Stop watching (records the duration)")
def end_live_view(camera_id: uuid.UUID, view_id: uuid.UUID, user: CurrentUser, db: DbSession) -> ViewLogOut:
    view = db.get(CameraViewLog, view_id)
    if view is None or view.camera_id != camera_id or view.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "View not found.")
    if view.ended_at is None:
        view.ended_at = att.utcnow()
        db.commit()
    return _view_out(view)


def _view_out(view: CameraViewLog) -> ViewLogOut:
    duration = int((view.ended_at - view.started_at).total_seconds()) if view.ended_at else None
    return ViewLogOut(
        id=view.id, camera_id=view.camera_id, camera_name=view.camera.name, user_id=view.user_id,
        user_name=view.user.full_name if view.user else None, started_at=view.started_at, ended_at=view.ended_at,
        duration_seconds=duration, ip_address=view.ip_address,
    )


@router.get("/camera-views", response_model=Page[ViewLogOut], dependencies=[Depends(require(P.AUDIT_VIEW))],
            summary="Log of live camera views (Super Admin)")
def view_log(
    db: DbSession,
    camera_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    date_from: Annotated[datetime | None, Query(alias="from")] = None,
    date_to: Annotated[datetime | None, Query(alias="to")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
) -> Page[ViewLogOut]:
    query = select(CameraViewLog)
    if camera_id:
        query = query.where(CameraViewLog.camera_id == camera_id)
    if user_id:
        query = query.where(CameraViewLog.user_id == user_id)
    if date_from:
        query = query.where(CameraViewLog.started_at >= att.to_utc(date_from))
    if date_to:
        query = query.where(CameraViewLog.started_at <= att.to_utc(date_to))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(CameraViewLog.started_at.desc()).offset((page - 1) * page_size).limit(page_size)).unique()
    return Page(items=[_view_out(v) for v in rows], total=total, page=page, page_size=page_size)


# ---------------------------------------------------------------- headcount (ATND-06)


@router.get("/headcount", response_model=Headcount, dependencies=[Depends(require(P.MONITORING_VIEW, P.ATTENDANCE_MANAGE))],
            summary="People in each branch from Entry/Exit zones today (ATND-06)")
def headcount(user: CurrentUser, db: DbSession, branch_id: uuid.UUID | None = None,
              day: Annotated[date | None, Query(alias="date")] = None) -> Headcount:
    day = day or att.today_local()
    start = att.at_local(day, time(0, 0))
    query = select(ZoneCount).where(ZoneCount.captured_at >= start, ZoneCount.captured_at < start + timedelta(days=1))
    branches = select(Branch).where(Branch.status == "active").order_by(Branch.name)
    allowed = allowed_branch_ids(user)
    if allowed is not None:
        query, branches = query.where(ZoneCount.branch_id.in_(allowed)), branches.where(Branch.id.in_(allowed))
    if branch_id:
        query, branches = query.where(ZoneCount.branch_id == branch_id), branches.where(Branch.id == branch_id)
    per_zone: dict[uuid.UUID, list[int]] = defaultdict(lambda: [0, 0])
    last: dict[uuid.UUID, datetime] = {}
    zone_branch: dict[uuid.UUID, uuid.UUID] = {}
    for row in db.scalars(query):
        per_zone[row.zone_id][0] += row.entered
        per_zone[row.zone_id][1] += row.exited
        zone_branch[row.zone_id] = row.branch_id
        last[row.branch_id] = max(last.get(row.branch_id, row.captured_at), row.captured_at)
    zones = {z.id: z for z in db.scalars(select(Zone).where(Zone.id.in_(list(per_zone)))).unique()} if per_zone else {}
    out = []
    for branch in db.scalars(branches).unique():
        items = [
            ZoneHeadcount(zone_id=zid, zone_name=zones[zid].name if zid in zones else "?", entered=v[0], exited=v[1])
            for zid, v in per_zone.items() if zone_branch[zid] == branch.id
        ]
        entered, exited = sum(z.entered for z in items), sum(z.exited for z in items)
        out.append(BranchHeadcount(branch_id=branch.id, branch_name=branch.name, entered=entered, exited=exited,
                                   inside=max(0, entered - exited), last_update=last.get(branch.id), zones=items))
    return Headcount(date=day.isoformat(), branches=out)
