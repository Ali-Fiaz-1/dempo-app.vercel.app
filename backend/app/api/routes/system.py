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
