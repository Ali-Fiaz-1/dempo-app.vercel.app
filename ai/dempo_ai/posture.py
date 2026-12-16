"""Posture rules for one frame (Annex B.2).

A frame is bad when at least one of these exceeds the profile limit (image coordinates, y grows downwards):
- Forward neck inclination: angle between the shoulder -> ear line and vertical (starting value 30°). It is measured on
  the side where ear and shoulder are both clearly seen (from an angle one ear is always hidden), or on the centres
  when both ears are seen.
- Torso lean: angle between the hip-centre -> shoulder-centre line and vertical (20°).
- Shoulder tilt: angle between the shoulder line and horizontal (10°). Only judged when the person faces the camera
  (both ears seen): from an angle the near shoulder looks lower even when the person sits straight (measurement round 1).
A frame is "uncertain" (not confident) when the person or the needed keypoints are below the confidence limits (POST-05).
The minute rule (bad when at least 60 % of the confident frames are bad) is in minute.py.
`neck_forward_ratio` (ear offset in shoulder widths) is kept as extra information for the event log.
"""

import math
from dataclasses import dataclass
from enum import StrEnum

from dempo_ai.keypoints import Keypoint, PersonPose


class Posture(StrEnum):
    GOOD = "good"
    BAD = "bad"
    UNCERTAIN = "uncertain"


@dataclass(frozen=True)
class PostureThresholds:
    max_neck_deg: float = 30.0
    max_torso_lean_deg: float = 20.0
    max_shoulder_tilt_deg: float = 10.0
    min_person_confidence: float = 0.5
    min_keypoint_confidence: float = 0.5


@dataclass(frozen=True)
class PostureResult:
    posture: Posture
    torso_lean_deg: float | None
    neck_forward_ratio: float | None
    reasons: list[str]
    neck_deg: float | None = None
    shoulder_tilt_deg: float | None = None


def _mid(a: Keypoint, b: Keypoint) -> tuple[float, float]:
    return (a.x + b.x) / 2, (a.y + b.y) / 2


def _visible(points: list[Keypoint], limit: float) -> bool:
    return all(p.confidence >= limit for p in points)


def torso_lean_degrees(person: PersonPose) -> float:
    sx, sy = _mid(person.point("left_shoulder"), person.point("right_shoulder"))
    hx, hy = _mid(person.point("left_hip"), person.point("right_hip"))
    dx, dy = sx - hx, hy - sy  # dy > 0 when the shoulders are above the hips
    return abs(math.degrees(math.atan2(dx, dy)))


def neck_forward_ratio(person: PersonPose) -> float:
    left_s, right_s = person.point("left_shoulder"), person.point("right_shoulder")
    shoulder_width = math.dist((left_s.x, left_s.y), (right_s.x, right_s.y)) or 1.0
    sx, _ = _mid(left_s, right_s)
    ex, _ = _mid(person.point("left_ear"), person.point("right_ear"))
    return abs(ex - sx) / shoulder_width


def _incline(shoulder: tuple[float, float], ear: tuple[float, float]) -> float:
    return abs(math.degrees(math.atan2(ear[0] - shoulder[0], shoulder[1] - ear[1])))  # 0 when the ear is straight above


def neck_inclination_degrees(person: PersonPose, min_confidence: float = 0.0) -> float | None:
    """Both ears seen: centre to centre. Otherwise the side whose ear and shoulder are both seen. None if neither."""
    ls, rs, le, re_ = (person.point(n) for n in ("left_shoulder", "right_shoulder", "left_ear", "right_ear"))
    if min(ls.confidence, rs.confidence, le.confidence, re_.confidence) >= min_confidence:
        return _incline(_mid(ls, rs), _mid(le, re_))
    sides = [(min(s.confidence, e.confidence), s, e) for s, e in ((ls, le), (rs, re_)) if min(s.confidence, e.confidence) >= min_confidence]
    if not sides:
        return None
    _, shoulder, ear = max(sides, key=lambda x: x[0])
    return _incline((shoulder.x, shoulder.y), (ear.x, ear.y))


def shoulder_tilt_degrees(person: PersonPose) -> float:
    left, right = person.point("left_shoulder"), person.point("right_shoulder")
    angle = abs(math.degrees(math.atan2(right.y - left.y, right.x - left.x)))
    return min(angle, 180 - angle)  # the same whichever way the person faces


def classify(person: PersonPose, thresholds: PostureThresholds = PostureThresholds()) -> PostureResult:
    if person.confidence < thresholds.min_person_confidence:
        return PostureResult(Posture.UNCERTAIN, None, None, ["low detection confidence"])

    torso = [person.point(n) for n in ("left_shoulder", "right_shoulder", "left_hip", "right_hip")]
    ears = [person.point("left_ear"), person.point("right_ear")]
    limit = thresholds.min_keypoint_confidence

    facing = _visible(torso[:2] + ears, limit)  # both shoulders and both ears: the person faces the camera
    lean = torso_lean_degrees(person) if _visible(torso, limit) else None
    neck_deg = neck_inclination_degrees(person, limit)
    neck = neck_forward_ratio(person) if facing else None
    tilt = shoulder_tilt_degrees(person) if facing else None
    if lean is None and neck_deg is None:
        return PostureResult(Posture.UNCERTAIN, None, None, ["shoulders, hips or ears not clearly visible"])

    reasons = []
    if neck_deg is not None and neck_deg > thresholds.max_neck_deg:
        reasons.append("head pushed forward")
    if lean is not None and lean > thresholds.max_torso_lean_deg:
        reasons.append(f"torso leaning {lean:.0f}°")
    if tilt is not None and tilt > thresholds.max_shoulder_tilt_deg:
        reasons.append("shoulders tilted")
    return PostureResult(Posture.BAD if reasons else Posture.GOOD, lean, neck, reasons, neck_deg, tilt)
