"""Web Push (Part 4.4, ALRT-08): a pop-up on the user's device even when DEMPO is closed.

Needs a VAPID key pair (VAPID_PUBLIC_KEY / VAPID_PRIVATE_KEY, made by scripts/make_vapid_keys.py). Without it, push is off and
nothing here does anything. A subscription the push service reports as gone (404 or 410) is deleted. A failing push never stops
the alert it belongs to.
"""

import json
import logging
import uuid
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import PushSubscription

log = logging.getLogger("dempo.push")
TIMEOUT = 5


def enabled() -> bool:
    return bool(settings.vapid_public_key and settings.vapid_private_key)


def _send(sub: PushSubscription, payload: str) -> int:
    """One push. Returns the HTTP status of the push service (0 when it could not be reached)."""
    from pywebpush import WebPushException, webpush

    try:
        webpush(
            subscription_info={"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}},
            data=payload, vapid_private_key=settings.vapid_private_key, vapid_claims={"sub": settings.vapid_subject}, timeout=TIMEOUT,
        )
        return 201
    except WebPushException as exc:
        return exc.response.status_code if exc.response is not None else 0
    except Exception as exc:  # noqa: BLE001 - never break the alert
        log.warning("push failed: %s", exc)
        return 0


def notify_users(db: Session, user_ids: Iterable[uuid.UUID], *, title: str, body: str | None, link: str | None, severity: str | None = None) -> int:
    """Push to every device of these users. Returns how many pushes were accepted."""
    if not enabled():
        return 0
    ids = list(user_ids)
    if not ids:
        return 0
    payload = json.dumps({"title": title, "body": body or "", "link": link or "/alerts", "severity": severity})
    sent = 0
    for sub in list(db.scalars(select(PushSubscription).where(PushSubscription.user_id.in_(ids)))):
        code = _send(sub, payload)
        if code in (404, 410):
            db.delete(sub)
        elif 200 <= code < 300:
            sent += 1
    return sent
