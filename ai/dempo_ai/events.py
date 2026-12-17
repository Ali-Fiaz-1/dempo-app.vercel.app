"""Posture events sent from the AI service to the backend (stored by the backend in Phase 2, POST-06)."""

import base64
import json
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import httpx


@dataclass
class PostureEvent:
    """Matches the backend's POST /api/v1/ai/posture-events (POST-06). The backend finds the employee from zone_id."""

    camera_id: str  # the camera's id from the backend (a UUID)
    person_index: int  # informational: the demo numbers the people in a frame
    posture: str  # good | bad | uncertain
    confidence: float
    torso_lean_deg: float | None
    neck_forward_ratio: float | None
    reasons: list[str] = field(default_factory=list)
    zone_id: str | None = None  # the seat zone the person is in (the backend's zone id)
    activity: str | None = None  # working | idle | inactive | absent (per-minute classification arrives in Part 2.3)
    kind: str = "change"  # change | minute
    frame_index: int = 0
    video_time_s: float = 0.0
    captured_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))

    def to_dict(self) -> dict:
        data = asdict(self)
        for key in ("confidence", "torso_lean_deg", "neck_forward_ratio", "video_time_s"):
            if data[key] is not None:
                data[key] = round(data[key], 3)
        return data


class JsonlSink:
    """Writes one event per line, used for the demo and for checking results by hand."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._file = path.open("w", encoding="utf-8")

    def send(self, event: PostureEvent) -> None:
        self._file.write(json.dumps(event.to_dict()) + "\n")

    def close(self) -> None:
        self._file.close()


class BackendError(RuntimeError):
    """The backend could not be used; the message says what to check."""


def normalise_backend_url(url: str) -> str:
    """https://host -> https://host/api/v1 (people forget the path). A URL that already has a path is kept as it is."""
    url = url.strip().rstrip("/")
    if httpx.URL(url).path in ("", "/"):
        url += "/api/v1"
    return url


def explain(code: int, host: str, body: str = "") -> str:
    if code == 0:
        return f"Cannot reach {host}: {body}. Check BACKEND_URL and this computer's internet connection."
    if code == 401:
        return "The server refused the service token. SERVICE_TOKEN here must be exactly the same as AI_SERVICE_TOKEN on the server."
    if code == 503:
        return "The server is not ready for the AI service: AI_SERVICE_TOKEN is not set on the server. Set it and redeploy."
    if code == 404:
        return "The server does not know this address. BACKEND_URL must end with /api/v1."
    return f"The server answered {code}: {body[:150]}"


RETRY_CODES = (0, 429, 502, 503, 504)  # nothing was stored, so asking again is safe


class BackendSink:
    """Posts events to the backend API with the service token (backend setting AI_SERVICE_TOKEN, here SERVICE_TOKEN).

    Network trouble never raises: methods return (status, message) with status 0 when the server could not be reached, and
    results that could not be sent are kept and sent with the next batch (up to 2000), so a short outage loses nothing.
    """

    path = "/ai/posture-events"
    MAX_PENDING = 2000

    def __init__(self, backend_url: str, token: str | None = None, timeout: float = 20.0, retries: int = 2):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        self.base_url = normalise_backend_url(backend_url)
        self.host = httpx.URL(self.base_url).host
        self.client = httpx.Client(base_url=self.base_url, headers=headers, timeout=timeout)
        self.retries = retries
        self.pending: list[PostureEvent] = []

    def _call(self, method: str, path: str, json_body=None) -> tuple[int, httpx.Response | None, str]:
        """(status, response, message). Retries connection failures and gateway errors a few times."""
        last: tuple[int, httpx.Response | None, str] = (0, None, "")
        for attempt in range(self.retries + 1):
            try:
                response = self.client.request(method, path, json=json_body)
                last = (response.status_code, response, response.text[:200])
            except httpx.HTTPError as error:
                last = (0, None, type(error).__name__)
            if last[0] not in RETRY_CODES:
                break
            if attempt < self.retries:
                time.sleep(1.5 * (attempt + 1))
        return last

    def _store(self, events: list[PostureEvent]) -> tuple[int, str]:
        code, response, body = self._call("POST", self.path, {"events": [e.to_dict() for e in events]})
        if code == 200 and response is not None:
            result = response.json()
            return 200, f"stored={result['stored']} no_consent={result['skipped_no_consent']} unknown={result['skipped_unknown']}"
        return code, explain(code, self.host, body)

    def send(self, event: PostureEvent) -> tuple[int, str]:
        """Returns (HTTP status, a short message). The backend skips events of employees who have not accepted the notice."""
        return self._store([event])

    def send_batch(self, events: list[PostureEvent]) -> tuple[int, str]:
        """Several events in one request (up to 500). Events that could not be sent are tried again with the next batch."""
        batch = (self.pending + events)[-self.MAX_PENDING :]
        if not batch:
            return 200, "nothing to send"
        self.pending = []
        sent_ok, message = (0, "")
        for start in range(0, len(batch), 500):
            code, message = self._store(batch[start : start + 500])
            if code != 200:
                if code in RETRY_CODES:
                    self.pending = batch[start:][-self.MAX_PENDING :]
                return code, message
            sent_ok = 200
        return sent_ok, message

    def cameras(self) -> list[dict]:
        """The cameras to run, with their zones (needs the service token)."""
        code, response, body = self._call("GET", "/ai/cameras")
        if code != 200 or response is None:
            raise BackendError(explain(code, self.host, body))
        return response.json()

    def heartbeat(self, camera_id: str, frames_analysed: int, period_seconds: float, error: str | None = None) -> tuple[int, str]:
        """CAMR-03: send every 30 to 60 seconds per camera: how many frames were analysed in that period.

        The backend shows the camera Offline after 2 minutes without frames, Degraded when the rate stays below half
        of 1 / frame interval for 2 minutes.
        """
        beat = {"camera_id": camera_id, "frames_analysed": frames_analysed, "period_seconds": period_seconds, "error": error}
        code, response, body = self._call("POST", "/ai/camera-heartbeat", {"heartbeats": [beat]})
        if code == 200 and response is not None:
            cameras = response.json()["cameras"]
            return 200, cameras[0]["status"] if cameras else "unknown camera"
        return code, explain(code, self.host, body)

    def snapshot(self, camera_id: str, jpeg: bytes) -> tuple[int, str]:
        """One picture of a camera, only after the Super Admin asked for it (to draw zones on). It is kept 24 hours on the server."""
        body_in = {"camera_id": camera_id, "image_base64": base64.b64encode(jpeg).decode()}
        code, response, body = self._call("POST", "/ai/camera-snapshot", body_in)
        return (200, "stored") if code == 200 and response is not None else (code, explain(code, self.host, body))

    def zone_count(self, camera_id: str, zone_id: str, entered: int, exited: int) -> tuple[int, str]:
        """ATND-06: people who entered and left through an Entry/Exit zone since the last call (nobody is identified)."""
        count = {"camera_id": camera_id, "zone_id": zone_id, "entered": entered, "exited": exited}
        code, response, body = self._call("POST", "/ai/zone-counts", {"counts": [count]})
        if code == 200 and response is not None:
            result = response.json()
            return 200, f"stored={result['stored']} skipped={result['skipped']}"
        return code, explain(code, self.host, body)

    def zone_alert(self, camera_id: str, zone_id: str, people: int) -> tuple[int, str]:
        """ALRT-06: a person is inside a Restricted zone (nobody is identified)."""
        body_in = {"camera_id": camera_id, "zone_id": zone_id, "people": people}
        code, response, body = self._call("POST", "/ai/zone-alerts", body_in)
        if code == 200 and response is not None:
            return 200, "raised" if response.json()["raised"] else "repeat"
        return code, explain(code, self.host, body)

    def close(self) -> None:
        self.client.close()
