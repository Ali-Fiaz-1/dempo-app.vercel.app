"""Webhooks (Part 4.3): DEMPO calls an address you choose when an alert or a suggestion is created.

Each call is a JSON POST signed with HMAC SHA-256 in the `X-DEMPO-Signature` header (`sha256=<hex>` of the raw body, using the
webhook's secret). A failed call never stops the alert; the result is kept on the webhook (last status and time). Only https
addresses that point to public servers are accepted, so a webhook cannot be used to reach machines inside the network.
"""

import hashlib
import hmac
import ipaddress
import json
import logging
import socket
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutil import utcnow
from app.models import Webhook

log = logging.getLogger("dempo.webhooks")
EVENTS = ("alert", "suggestion")
TIMEOUT = 4.0


def check_url(url: str) -> None:
    """Raise 422 unless the address is https and points to a public server."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise HTTPException(422, "A webhook address must start with https://")
    try:
        infos = socket.getaddrinfo(parsed.hostname, parsed.port or 443, proto=socket.IPPROTO_TCP)
    except OSError as exc:
        raise HTTPException(422, "That address could not be found.") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise HTTPException(422, "That address is not a public server.")


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def post(hook: Webhook, event: str, payload: dict) -> str:
    """Send one call. Returns a short status line (never raises)."""
    body = json.dumps({"event": event, "sent_at": utcnow().isoformat() + "Z", "data": payload}, default=str).encode()
    try:
        check_url(hook.url)  # checked again at send time in case the name now points somewhere else
        r = httpx.post(hook.url, content=body, timeout=TIMEOUT, follow_redirects=False,
                       headers={"Content-Type": "application/json", "X-DEMPO-Event": event, "X-DEMPO-Signature": sign(hook.secret, body)})
        return f"HTTP {r.status_code}"
    except HTTPException as exc:
        return f"Blocked: {exc.detail}"[:120]
    except Exception as exc:  # noqa: BLE001 - a failing receiver must never break DEMPO
        log.warning("webhook %s failed: %s", hook.name, exc)
        return f"Failed: {type(exc).__name__}"[:120]


def emit(db: Session, event: str, payload: dict) -> int:
    """Call every active webhook that listens to this event. Returns how many were called."""
    hooks = [h for h in db.scalars(select(Webhook).where(Webhook.is_active.is_(True))) if event in (h.events or [])]
    for hook in hooks:
        hook.last_status = post(hook, event, payload)
        hook.last_at = utcnow()
    return len(hooks)
