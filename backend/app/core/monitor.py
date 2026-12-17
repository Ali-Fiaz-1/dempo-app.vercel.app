"""Error and uptime monitoring.

- Every unhandled error gets a short error id. The user sees the id, the log and the status page show the same id, so a report can be matched.
- With SENTRY_DSN set (and the sentry-sdk package installed, it is in requirements.txt) errors also go to Sentry.
- The last errors since the server started are kept in memory for the Super Admin's status page (GET /api/v1/system/status).
- Uptime itself must be watched from outside: point an uptime monitor at GET /health (it answers 503 when the database is down).
"""

import logging
import secrets
from collections import deque
from datetime import datetime

from app.core.config import settings
from app.core.timeutil import utcnow

log = logging.getLogger("dempo")
RECENT: deque[dict] = deque(maxlen=20)
STATE = {"errors_since_start": 0, "started_at": utcnow(), "sentry": False}


def init_sentry() -> None:
    if not settings.sentry_dsn:
        return
    try:
        import sentry_sdk  # noqa: PLC0415 - optional package
    except ImportError:
        log.warning("SENTRY_DSN is set but the sentry-sdk package is not installed.")
        return
    sentry_sdk.init(dsn=settings.sentry_dsn, environment=settings.environment, traces_sample_rate=0.0, send_default_pii=False)
    STATE["sentry"] = True


def record_error(path: str, method: str, exc: BaseException) -> str:
    """Log an unhandled error and return its id."""
    error_id = secrets.token_hex(4).upper()
    STATE["errors_since_start"] += 1
    RECENT.appendleft({"id": error_id, "at": utcnow(), "method": method, "path": path, "type": type(exc).__name__})
    log.error("Unhandled error %s on %s %s", error_id, method, path, exc_info=exc)
    if STATE["sentry"]:
        import sentry_sdk  # noqa: PLC0415

        with sentry_sdk.new_scope() as scope:
            scope.set_tag("error_id", error_id)
            sentry_sdk.capture_exception(exc)
    return error_id


def recent() -> list[dict]:
    return [{**e, "at": e["at"].isoformat() if isinstance(e["at"], datetime) else e["at"]} for e in RECENT]
