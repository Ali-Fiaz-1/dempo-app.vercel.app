"""Seat zones and the entry/exit counter (Part 3.3).

Zones are drawn in the web app as polygons whose corners are fractions (0 to 1) of the frame, so they work at any
resolution. The AI service gets them from the backend (`GET /ai/cameras`).
"""

from dataclasses import dataclass, field

from dempo_ai.keypoints import PersonPose
from dempo_ai.tracker import Track


@dataclass(frozen=True)
class Zone:
    id: str
    name: str
    zone_type: str  # work_seat | entry_exit | restricted
    polygon: list[tuple[float, float]]
    has_employee: bool = False
    profile: dict | None = None  # the seat employee's threshold profile (POST-04), from the backend

    @classmethod
    def from_api(cls, data: dict) -> "Zone":
        return cls(
            id=data["id"], name=data["name"], zone_type=data["zone_type"],
            polygon=[(float(x), float(y)) for x, y in data["polygon"]], has_employee=bool(data.get("has_employee")),
            profile=data.get("profile"),
        )


def point_in_polygon(x: float, y: float, polygon: list[tuple[float, float]]) -> bool:
    inside = False
    j = len(polygon) - 1
    for i, (xi, yi) in enumerate(polygon):
        xj, yj = polygon[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def anchor(person: PersonPose, width: int, height: int) -> tuple[float, float]:
    """Where the person "is" in the picture, as fractions of the frame: the middle of the body box."""
    cx, cy = person.center
    return cx / width, cy / height


def people_in_zone(people: list[PersonPose], zone: Zone, width: int, height: int) -> list[PersonPose]:
    return [p for p in people if point_in_polygon(*anchor(p, width, height), zone.polygon)]


def best_in_zone(people: list[PersonPose], zone: Zone, width: int, height: int) -> PersonPose | None:
    """If two people are in one seat zone, the one detected most clearly is the seat's person."""
    inside = people_in_zone(people, zone, width, height)
    return max(inside, key=lambda p: p.confidence) if inside else None


class RestrictedZoneWatcher:
    """ALRT-06: tells when somebody stays inside a Restricted zone for a few frames in a row.

    One short walk past the edge of the zone is not an alert; `frames` frames in a row are. After an alert the zone is quiet
    for `cooldown` seconds of video time.
    """

    def __init__(self, zone: Zone, frames: int = 3, cooldown: float = 60.0):
        self.zone, self.frames, self.cooldown = zone, frames, cooldown
        self._streak = 0
        self._last_alert: float | None = None

    def update(self, people: list[PersonPose], width: int, height: int, at: float) -> int:
        """Returns how many people are inside when an alert is due, otherwise 0."""
        inside = len(people_in_zone(people, self.zone, width, height))
        self._streak = self._streak + 1 if inside else 0
        if self._streak < self.frames:
            return 0
        if self._last_alert is not None and at - self._last_alert < self.cooldown:
            return 0
        self._last_alert = at
        return inside


@dataclass
class _Pass:
    start_y: float
    last_y: float
    frames: int = 1
    missed: int = 0


@dataclass
class EntryExitCounter:
    """ATND-06: counts people walking through a door zone, without knowing who they are.

    The camera is assumed to look at the door from inside the room, so a person walking *toward* the camera (down the
    picture) is coming in and one walking *away* (up the picture) is leaving. Set `toward_camera_is_entry=False` if the
    camera looks the other way. A pass counts once the person moved at least `min_move` of the frame height.
    """

    zone: Zone
    min_move: float = 0.08
    max_missed_frames: int = 3
    toward_camera_is_entry: bool = True
    entered: int = 0
    exited: int = 0
    _passes: dict[int, _Pass] = field(default_factory=dict)

    def update(self, tracks: list[Track], width: int, height: int) -> None:
        seen = set()
        for track in tracks:
            x, y = track.center[0] / width, track.center[1] / height
            if not point_in_polygon(x, y, self.zone.polygon):
                continue
            seen.add(track.id)
            current = self._passes.get(track.id)
            if current is None:
                self._passes[track.id] = _Pass(start_y=y, last_y=y)
            else:
                current.last_y, current.frames, current.missed = y, current.frames + 1, 0
        for track_id in list(self._passes):
            if track_id in seen:
                continue
            current = self._passes[track_id]
            current.missed += 1
            if current.missed > self.max_missed_frames:
                self._finish(self._passes.pop(track_id))

    def flush(self) -> None:
        for current in self._passes.values():
            self._finish(current)
        self._passes.clear()

    def _finish(self, current: _Pass) -> None:
        move = current.last_y - current.start_y
        if abs(move) < self.min_move:
            return
        toward = move > 0
        if toward == self.toward_camera_is_entry:
            self.entered += 1
        else:
            self.exited += 1

    def take(self) -> tuple[int, int]:
        """Counts since the last call (finished passes only), then reset."""
        counts = (self.entered, self.exited)
        self.entered = self.exited = 0
        return counts
