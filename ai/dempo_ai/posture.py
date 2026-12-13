"""First-draft posture rules for one frame.

Phase 1 gives a per-frame posture label from body geometry. Phase 2 adds the per-minute
classification, activity state (Working / Idle / Inactive / Absent), threshold profiles and
measurement against labelled clips (POST-03, POST-04, Annex B).

Rules (image coordinates, y grows downwards):
- Torso lean: angle between the hip-centre -> shoulder-centre line and vertical.
- Neck forward: horizontal distance from the ears' centre to the shoulders' centre,
  divided by shoulder width (forward-head posture).
A pose is "uncertain" when the person or the needed keypoints are below the confidence limits (POST-05).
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
    max_torso_lean_deg: float = 20.0
    max_neck_forward_ratio: float = 0.45
    min_person_confidence: float = 0.5
    min_keypoint_confidence: float = 0.5


@dataclass(frozen=True)
class PostureResult:
    posture: Posture
    torso_lean_deg: float | None
    neck_forward_ratio: float | None
    reasons: list[str]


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


def classify(person: PersonPose, thresholds: PostureThresholds = PostureThresholds()) -> PostureResult:
    if person.confidence < thresholds.min_person_confidence:
        return PostureResult(Posture.UNCERTAIN, None, None, ["low detection confidence"])

    torso = [person.point(n) for n in ("left_shoulder", "right_shoulder", "left_hip", "right_hip")]
    ears = [person.point("left_ear"), person.point("right_ear")]
    limit = thresholds.min_keypoint_confidence

    lean = torso_lean_degrees(person) if _visible(torso, limit) else None
    neck = neck_forward_ratio(person) if _visible(torso[:2] + ears, limit) else None
    if lean is None and neck is None:
        return PostureResult(Posture.UNCERTAIN, None, None, ["shoulders, hips or ears not clearly visible"])

    reasons = []
    if lean is not None and lean > thresholds.max_torso_lean_deg:
        reasons.append(f"torso leaning {lean:.0f}°")
    if neck is not None and neck > thresholds.max_neck_forward_ratio:
        reasons.append("head pushed forward")
    return PostureResult(Posture.BAD if reasons else Posture.GOOD, lean, neck, reasons)
