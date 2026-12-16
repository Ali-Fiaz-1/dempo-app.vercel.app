"""ICE servers for live viewing (Part 3.4): STUN always, and a TURN relay when one is set up.

Many networks (mobile data, office Wi-Fi with client isolation, routers without hairpinning) block a direct connection
between two browsers. A TURN relay passes the encrypted video through instead. With Cloudflare TURN the server asks for
short-lived credentials (the TURN key secret never reaches a browser); a fixed TURN server can be set instead.
"""

import json
import logging
import time
import urllib.error
import urllib.request

from app.core.config import settings

log = logging.getLogger(__name__)

CLOUDFLARE_URL = "https://rtc.live.cloudflare.com/v1/turn/keys/{key}/credentials/generate-ice-servers"
TTL_SECONDS = 6 * 3600  # credentials last 6 h; a view never lasts that long
REUSE_SECONDS = 3600  # reuse one set for an hour, then ask again (leaves 5 h for views that start late)

_cache: dict = {"servers": None, "until": 0.0}


def _stun() -> list[dict]:
    urls = [u.strip() for u in settings.stun_urls.split(",") if u.strip()]
    return [{"urls": urls}] if urls else []


def _fixed_turn() -> list[dict]:
    if not settings.turn_urls:
        return []
    return [{"urls": [u.strip() for u in settings.turn_urls.split(",") if u.strip()],
             "username": settings.turn_username, "credential": settings.turn_credential}]


def _clean(value: str | None) -> str:
    """A value pasted into a dashboard can carry spaces, quotes or a second copy on a new line; keep the first line."""
    for line in (value or "").splitlines():
        line = line.strip().strip('"').strip("'").strip()
        if line:
            half = len(line) // 2
            if len(line) % 2 == 0 and line[:half] == line[half:]:
                return line[:half]  # the same value pasted twice in a row
            return line
    return ""


def _cloudflare() -> list[dict] | None:
    """Short-lived ICE servers from Cloudflare, or None if not set up or the call fails."""
    key, token = _clean(settings.cloudflare_turn_key_id), _clean(settings.cloudflare_turn_key_token)
    if not (key and token):
        return None
    now = time.monotonic()
    if _cache["servers"] and now < _cache["until"]:
        return _cache["servers"]
    request = urllib.request.Request(
        CLOUDFLARE_URL.format(key=key),
        data=json.dumps({"ttl": TTL_SECONDS}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 # Cloudflare's bot check refuses Python's default client name (error 1010, HTTP 403)
                 "User-Agent": "dempo-backend/1.0"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:  # noqa: S310 - fixed https address
            servers = json.loads(response.read())["iceServers"]
    except urllib.error.HTTPError as exc:  # 401/403: wrong key ID or token
        # Safe hint for fixing the dashboard values: never the token, only the key ID's start and both lengths
        log.warning("Cloudflare TURN credentials refused: HTTP %s (key id %s..., %d chars; token %d chars)",
                    exc.code, key[:4], len(key), len(token))
        return None
    except Exception as exc:  # noqa: BLE001 - never let the relay break a view; STUN still works on easy networks
        log.warning("Cloudflare TURN credentials failed: %s", exc.__class__.__name__)
        return None
    servers = servers if isinstance(servers, list) else [servers]
    _cache.update(servers=servers, until=now + REUSE_SECONDS)
    return servers


def ice_servers() -> list[dict]:
    cloudflare = _cloudflare()
    if cloudflare:
        return cloudflare  # includes Cloudflare's own STUN
    return _stun() + _fixed_turn()


def relay_available() -> bool:
    return bool(settings.turn_urls or (_clean(settings.cloudflare_turn_key_id) and _clean(settings.cloudflare_turn_key_token)))
