"""In-process scheduler for the VPS (SCHEDULER_ENABLED=true). Runs `tick` every 5 minutes and `nightly` once a day after 00:10.

On Vercel there is no long-running process; Vercel Cron calls /system/cron/tick and /system/cron/nightly instead. A run that
already happened today (found in the audit log) is not repeated, so a restart or a second copy cannot run the night twice.
"""

import logging
import threading
import time
from datetime import time as clock_time

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models import AuditLog
from app.services import attendance_service as att
from app.services import audit, jobs

log = logging.getLogger("dempo.scheduler")
TICK_SECONDS = 300
NIGHTLY_AFTER = clock_time(0, 10)


def _already_ran(db, action: str, day) -> bool:
    start = att.at_local(day, clock_time(0, 0))
    return db.scalar(select(AuditLog.id).where(AuditLog.action == action, AuditLog.created_at >= start).limit(1)) is not None


def run_job(name: str) -> dict:
    """Run one job in its own session and write it to the audit log. Never raises."""
    with SessionLocal() as db:
        try:
            result = {"tick": jobs.tick, "nightly": jobs.nightly}[name](db)
            audit.record(db, f"job_{name}", actor_email="scheduler", entity="job", details={k: str(v) for k, v in result.items()})
            db.commit()
            return result
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            log.exception("job %s failed", name)
            audit.record(db, f"job_{name}_failed", actor_email="scheduler", entity="job", details={"error": type(exc).__name__})
            db.commit()
            return {"error": type(exc).__name__}


def _loop(stop: threading.Event) -> None:
    last_tick = 0.0
    while not stop.wait(30):
        now = time.monotonic()
        if now - last_tick >= TICK_SECONDS:
            last_tick = now
            run_job("tick")
        local = att.to_local(att.utcnow())
        if local.time() >= NIGHTLY_AFTER:
            with SessionLocal() as db:
                due = not _already_ran(db, "job_nightly", local.date())
            if due:
                run_job("nightly")


def start() -> threading.Event:
    stop = threading.Event()
    threading.Thread(target=_loop, args=(stop,), name="dempo-scheduler", daemon=True).start()
    log.info("scheduler started")
    return stop
