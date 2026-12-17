"""Scheduler endpoints (Part 4.4). Vercel Cron and any external scheduler call these with `Authorization: Bearer <CRON_SECRET>`;
a Super Admin can also run them from the app."""

import hmac
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from app.api.deps import DbSession, require
from app.core.config import settings
from app.core.permissions import P
from app.models import User
from app.services import audit, jobs

router = APIRouter(prefix="/system", tags=["System"])

Admin = Annotated[User, Depends(require(P.SETTINGS_MANAGE))]


def _cron_only(authorization: str | None) -> None:
    if not settings.cron_secret:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The scheduler is not configured.")
    expected = f"Bearer {settings.cron_secret}"
    if authorization is None or not hmac.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not allowed.")


@router.get("/status", summary="Is the system healthy? Version, database, scheduler, errors (Super Admin)")
def status_page(_: Admin, db: DbSession) -> dict:
    from sqlalchemy import func, select, text

    from app.core import monitor
    from app.core.timeutil import utcnow
    from app.models import AuditLog
    from app.services import push

    now = utcnow()

    def last(action: str):
        return db.scalar(select(func.max(AuditLog.created_at)).where(AuditLog.action == action))

    tick, nightly = last("job_tick"), last("job_nightly")
    db.execute(text("SELECT 1"))
    minutes = lambda t: None if t is None else int((now - t).total_seconds() // 60)  # noqa: E731
    return {
        "version": "0.1.1", "environment": settings.environment, "database": "ok", "server_time": now.isoformat(),
        "scheduler": {
            "last_tick_at": tick.isoformat() if tick else None, "minutes_since_tick": minutes(tick), "tick_late": tick is None or minutes(tick) > 15,
            "last_nightly_at": nightly.isoformat() if nightly else None, "minutes_since_nightly": minutes(nightly),
            "nightly_late": nightly is None or minutes(nightly) > 26 * 60,
        },
        "services": {
            "email": bool(settings.smtp_host), "push": push.enabled(), "error_tracking": monitor.STATE["sentry"],
            "ai_service": bool(settings.ai_service_token),
        },
        "errors": {"since_start": monitor.STATE["errors_since_start"], "recent": monitor.recent()},
        "note": "Watch /health from outside with an uptime monitor; it answers 503 when the database is down.",
    }


@router.get("/cron/tick", include_in_schema=False)
def cron_tick(request: Request, db: DbSession, authorization: Annotated[str | None, Header()] = None) -> dict:
    _cron_only(authorization)
    result = jobs.tick(db)
    audit.record(db, "job_tick", actor_email="scheduler", entity="job", details={k: str(v) for k, v in result.items()}, request=request)
    db.commit()
    return result


@router.get("/cron/nightly", include_in_schema=False)
def cron_nightly(request: Request, db: DbSession, authorization: Annotated[str | None, Header()] = None) -> dict:
    _cron_only(authorization)
    result = jobs.nightly(db)
    audit.record(db, "job_nightly", actor_email="scheduler", entity="job", details={k: str(v) for k, v in result.items()}, request=request)
    db.commit()
    return result


@router.post("/run/{job}", summary="Run a scheduled job now (Super Admin)")
def run_now(job: str, user: Admin, db: DbSession, request: Request) -> dict:
    if job not in ("tick", "nightly"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown job.")
    result = {"tick": jobs.tick, "nightly": jobs.nightly}[job](db)
    audit.record(db, f"job_{job}", user=user, entity="job", details={k: str(v) for k, v in result.items()}, request=request)
    db.commit()
    return result
