"""Posture events sent from the AI service to the backend (stored by the backend in Phase 2, POST-06)."""

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import httpx


@dataclass
class PostureEvent:
    camera_id: str
    person_index: int  # in Phase 2 this becomes the employee, from the seat zone (CAMR-08)
    posture: str  # good | bad | uncertain
    confidence: float
    torso_lean_deg: float | None
    neck_forward_ratio: float | None
    reasons: list[str] = field(default_factory=list)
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
    """Posts events to the backend API. The receiving endpoint is part of Phase 2 (POST-06)."""

    path = "/ai/posture-events"

    def __init__(self, backend_url: str, token: str | None = None, timeout: float = 5.0):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        self.client = httpx.Client(base_url=backend_url.rstrip("/"), headers=headers, timeout=timeout)

    def send(self, event: PostureEvent) -> int:
        response = self.client.post(self.path, json=event.to_dict())
        return response.status_code

    def close(self) -> None:
        self.client.close()
