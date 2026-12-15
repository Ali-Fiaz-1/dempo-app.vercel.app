"""CAMR-03: camera health.

  Offline  - no frames analysed for 2 minutes
  Degraded - frames arrive, but below half of the configured rate (1 / frame interval) for 2 minutes
  Online   - otherwise

The AI service reports each camera every 30 to 60 seconds (POST /ai/camera-heartbeat: frames analysed in a period);
posture results and entry/exit counts also prove frames are arriving. The staging host has no always-running
scheduler, so the status is re-evaluated whenever cameras are read, the live board is read, or a manager's app polls
the notification counter (every 10 seconds) - well within the 3 minutes of the acceptance test.

When a camera that was working goes Offline, the Super Admin and that branch's managers get an alert in the
notification centre (ALRT-05; alert history and acknowledgement come with the other alerts in Phase 3).
"""

from collections.abc import Iterable
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import allowed_branch_ids, has_permission
from app.core.config import settings
from app.core.permissions import P
from app.models import Camera, CameraStatusChange, User
from app.services import attendance_service as att


def expected_fps(camera: Camera) -> float:
    return 1 / max(1, camera.frame_interval_seconds)


def evaluate(camera: Camera, now: datetime) -> str:
    if camera.source_type == "webcam":  # browser webcams come and go with the person at the desk; no offline alerts
        return "online" if camera.is_active else "offline"
    if not camera.is_active or camera.last_seen_at is None:
        return "offline"
    if now - camera.last_seen_at >= timedelta(seconds=settings.camera_offline_seconds):
        return "offline"
    if camera.low_fps_since is not None and now - camera.low_fps_since >= timedelta(seconds=settings.camera_degraded_seconds):
        return "degraded"
    return "online"


def _recipients(db: Session, camera: Camera) -> list[User]:
    users = db.scalars(select(User).where(User.is_active.is_(True))).unique()
    return [
        u for u in users
        if has_permission(u, P.CAMERAS_MANAGE) or (has_permission(u, P.MONITORING_VIEW) and u.branch_id == camera.branch_id)
    ]


def refresh(db: Session, camera: Camera, now: datetime | None = None) -> bool:
    """Re-evaluate one camera; store the change and alert on a working camera going Offline. True if it changed."""
    from app.services import notifications as notes  # import here: notifications also refreshes cameras

    now = now or att.utcnow()
    new = evaluate(camera, now)
    if new == camera.status:
        return False
    previous = camera.status
    camera.status, camera.status_changed_at = new, now
    change = CameraStatusChange(camera_id=camera.id, status=new, previous_status=previous, changed_at=now)
    db.add(change)
    db.flush()
    if new == "offline" and previous in ("online", "degraded") and camera.last_seen_at is not None:
        for user in _recipients(db, camera):
            notes.notify(
                db, user.id, kind="camera_offline", category="alert", severity="medium",
                title=f"Camera offline: {camera.name}",
                body=f"No frames since {att.to_local(camera.last_seen_at).strftime('%H:%M')}.",
                link=f"/cameras/{camera.id}", entity="camera", entity_id=camera.id, dedupe_key=f"camera_offline:{change.id}",
            )
    return True


def refresh_all(db: Session, cameras: Iterable[Camera] | None = None) -> int:
    now = att.utcnow()
    cameras = list(cameras) if cameras is not None else list(db.scalars(select(Camera)))
    changed = sum(1 for camera in cameras if refresh(db, camera, now))
    db.flush()
    return changed


def refresh_for_user(db: Session, user: User) -> None:
    """Cameras this user may see, for users who watch cameras (Super Admin, Branch Managers)."""
    if not has_permission(user, P.CAMERAS_MANAGE, P.MONITORING_VIEW):
        return
    query = select(Camera)
    allowed = allowed_branch_ids(user)
    if allowed is not None:
        query = query.where(Camera.branch_id.in_(allowed))
    refresh_all(db, db.scalars(query))


def frames_seen(camera: Camera, at: datetime) -> None:
    """Frames were analysed at this time (a posture result or an entry/exit count arrived)."""
    if camera.last_seen_at is None or at > camera.last_seen_at:
        camera.last_seen_at = at


def heartbeat(camera: Camera, frames: int, period_seconds: float, at: datetime) -> None:
    """The AI analysed `frames` frames of this camera in the last `period_seconds` seconds."""
    fps = frames / period_seconds
    camera.last_fps = round(fps, 3)
    if frames > 0:
        frames_seen(camera, at)
    if fps < expected_fps(camera) / 2:
        if camera.low_fps_since is None:
            camera.low_fps_since = at - timedelta(seconds=period_seconds)
    else:
        camera.low_fps_since = None
