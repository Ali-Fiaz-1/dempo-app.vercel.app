"""Posture events sent from the AI service to the backend (stored by the backend in Phase 2, POST-06)."""

import json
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


class BackendSink:
    """Posts events to the backend API with the service token (backend setting AI_SERVICE_TOKEN, here SERVICE_TOKEN)."""

    path = "/ai/posture-events"

    def __init__(self, backend_url: str, token: str | None = None, timeout: float = 10.0):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        self.client = httpx.Client(base_url=backend_url.rstrip("/"), headers=headers, timeout=timeout)

    def send(self, event: PostureEvent) -> tuple[int, str]:
        """Returns (HTTP status, a short message). The backend skips events of employees who have not accepted the notice."""
        response = self.client.post(self.path, json={"events": [event.to_dict()]})
        if response.status_code == 200:
            result = response.json()
            return 200, f"stored={result['stored']} no_consent={result['skipped_no_consent']} unknown={result['skipped_unknown']}"
        return response.status_code, response.text[:200]

    def send_batch(self, events: list[PostureEvent]) -> tuple[int, str]:
        """Several events in one request (up to 500)."""
        if not events:
            return 200, "nothing to send"
        response = self.client.post(self.path, json={"events": [e.to_dict() for e in events]})
        if response.status_code == 200:
            result = response.json()
            return 200, f"stored={result['stored']} no_consent={result['skipped_no_consent']} unknown={result['skipped_unknown']}"
        return response.status_code, response.text[:200]

    def cameras(self) -> list[dict]:
        """The cameras to run, with their zones (needs the service token)."""
        response = self.client.get("/ai/cameras")
        response.raise_for_status()
        return response.json()

    def heartbeat(self, camera_id: str, frames_analysed: int, period_seconds: float, error: str | None = None) -> tuple[int, str]:
        """CAMR-03: send every 30 to 60 seconds per camera: how many frames were analysed in that period.

        The backend shows the camera Offline after 2 minutes without frames, Degraded when the rate stays below half
        of 1 / frame interval for 2 minutes.
        """
        beat = {"camera_id": camera_id, "frames_analysed": frames_analysed, "period_seconds": period_seconds, "error": error}
        response = self.client.post("/ai/camera-heartbeat", json={"heartbeats": [beat]})
        if response.status_code == 200:
            cameras = response.json()["cameras"]
            return 200, cameras[0]["status"] if cameras else "unknown camera"
        return response.status_code, response.text[:200]

    def zone_count(self, camera_id: str, zone_id: str, entered: int, exited: int) -> tuple[int, str]:
        """ATND-06: people who entered and left through an Entry/Exit zone since the last call (nobody is identified)."""
        count = {"camera_id": camera_id, "zone_id": zone_id, "entered": entered, "exited": exited}
        response = self.client.post("/ai/zone-counts", json={"counts": [count]})
        if response.status_code == 200:
            result = response.json()
            return 200, f"stored={result['stored']} skipped={result['skipped']}"
        return response.status_code, response.text[:200]

    def zone_alert(self, camera_id: str, zone_id: str, people: int) -> tuple[int, str]:
        """ALRT-06: a person is inside a Restricted zone (nobody is identified)."""
        body = {"camera_id": camera_id, "zone_id": zone_id, "people": people}
        response = self.client.post("/ai/zone-alerts", json=body)
        if response.status_code == 200:
            return 200, "raised" if response.json()["raised"] else "repeat"
        return response.status_code, response.text[:200]

    def close(self) -> None:
        self.client.close()
