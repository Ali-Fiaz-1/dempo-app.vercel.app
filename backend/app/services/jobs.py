"""Scheduled jobs (Part 4.4). The same functions run from Vercel Cron, from the in-process scheduler on the VPS, and on demand.

- `tick`    every 5 minutes: the time-based alert rules (score drop, late, overwork) for everyone, even with no manager online.
- `nightly` shortly after midnight: close yesterday (absent and auto check-out), finalise its scores, run the AI suggestion
            rules, and remove data older than the retention setting (NFR-05).
Each run is written to the audit log by whoever calls it.
"""

import os
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.timeutil import utcnow
from app.models import AuditLog, CameraSnapshot, Employee, FaceChallenge, Notification, PostureEvent
from app.services import agent, alerts, audit, scoring, weekly_report
from app.services import attendance_service as att
from app.services import company_settings as company


def _employees(db: Session) -> list[Employee]:
    return list(db.scalars(select(Employee).where(Employee.status != "inactive")).unique())


def tick(db: Session) -> dict:
    raised = alerts.run_time_rules(db, _employees(db))
    db.commit()
    return {"alerts_raised": raised}


def tick_if_due(db: Session) -> None:
    """On Vercel there is no 5-minute timer (the free plan only allows daily ones), so the first poll of the bell after 5 quiet minutes
    runs the tick. The run is written to the audit log first, so a second request at the same moment sees it and does not repeat it.
    On the VPS the built-in scheduler does this and nothing happens here. Never raises."""
    if settings.scheduler_enabled or not os.environ.get("VERCEL"):
        return
    try:
        last = db.scalar(select(AuditLog.created_at).where(AuditLog.action == "job_tick").order_by(AuditLog.created_at.desc()).limit(1))
        if last is not None and utcnow() - last < timedelta(minutes=5):
            return
        audit.record(db, "job_tick", actor_email="scheduler", entity="job", details={"by": "first request after 5 minutes"})
        db.commit()
        result = tick(db)
        audit.record(db, "job_tick_done", actor_email="scheduler", entity="job", details={k: str(v) for k, v in result.items()})
        db.commit()
    except Exception:  # noqa: BLE001 - a failed tick must never break the page that happened to trigger it
        db.rollback()


def purge(db: Session) -> dict:
    """Delete posture events, audit entries and read notifications older than the retention setting (default 12 months)."""
    cutoff = att.utcnow() - timedelta(days=company.get(db).data_retention_days)
    counts = {}
    for name, model, column in (
        ("posture_events", PostureEvent, PostureEvent.captured_at),
        ("audit_logs", AuditLog, AuditLog.created_at),
    ):
        counts[name] = db.execute(delete(model).where(column < cutoff)).rowcount or 0
    counts["notifications"] = db.execute(delete(Notification).where(Notification.created_at < cutoff, Notification.read_at.is_not(None))).rowcount or 0
    counts["camera_snapshots"] = db.execute(delete(CameraSnapshot).where(CameraSnapshot.taken_at < att.utcnow() - timedelta(hours=24))).rowcount or 0
    counts["face_challenges"] = db.execute(delete(FaceChallenge).where(FaceChallenge.expires_at < att.utcnow() - timedelta(days=1))).rowcount or 0
    return counts


def nightly(db: Session) -> dict:
    yesterday = att.today_local() - timedelta(days=1)
    closed = att.close_day(db, yesterday)
    db.commit()
    employees = _employees(db)
    scoring.ensure(db, employees, yesterday, yesterday)
    db.commit()
    suggestions = agent.run(db, employees)
    db.commit()
    purged = purge(db)
    db.commit()
    result = {"day": yesterday.isoformat(), "absent_marked": closed["absent_marked"], "auto_checkouts": closed["auto_checkouts"],
              "suggestions": len(suggestions), "purged": purged}
    if att.today_local().weekday() == 0:  # Monday: last week's summary to the managers
        result["weekly_report"] = weekly_report.send_weekly(db)
    return result
