"""Activity states for one minute (Part 3.3): Working, Idle, Inactive or Absent.

Two things are measured over the frames of the minute:
- presence: the share of frames in which the person is at the seat;
- motion: how much the upper body (head, shoulders, elbows, wrists) moves between frames, in shoulder widths, so it does
  not depend on how far the camera is.

Absent   = present in fewer than `absent_present_ratio` of the frames.
Working  = moving at least `working_motion` per frame (typing, reaching, turning).
Idle     = small movement, at least `idle_motion` (sitting, reading, thinking).
Inactive = present but frozen below `idle_motion` for the whole minute (for example asleep, or a still photo).
The numbers are starting values; the measurement rounds on the client's own clips (Parts 3.5 and 4.4) tune them.
"""

import math
from dataclasses import dataclass
from enum import StrEnum

from dempo_ai.keypoints import PersonPose


class Activity(StrEnum):
    WORKING = "working"
    IDLE = "idle"
    INACTIVE = "inactive"
    ABSENT = "absent"


@dataclass(frozen=True)
class ActivityThresholds:
    absent_present_ratio: float = 0.2
    working_motion: float = 0.03  # shoulder widths per frame
    idle_motion: float = 0.008
    min_keypoint_confidence: float = 0.4


_UPPER = ("nose", "left_shoulder", "right_shoulder", "left_elbow", "right_elbow", "left_wrist", "right_wrist")


def motion_score(previous: PersonPose | None, current: PersonPose, min_confidence: float = 0.4) -> float | None:
    """Average movement of the upper-body points since the previous frame, in shoulder widths. None when not measurable."""
    if previous is None:
        return None
    left, right = current.point("left_shoulder"), current.point("right_shoulder")
    if left.confidence < min_confidence or right.confidence < min_confidence:
        return None
    width = math.dist((left.x, left.y), (right.x, right.y))
    if width < 1e-6:
        return None
    moves = []
    for name in _UPPER:
        a, b = previous.point(name), current.point(name)
        if a.confidence >= min_confidence and b.confidence >= min_confidence:
            moves.append(math.dist((a.x, a.y), (b.x, b.y)) / width)
    return sum(moves) / len(moves) if moves else None


def classify_minute(present_ratio: float, mean_motion: float | None, thresholds: ActivityThresholds = ActivityThresholds()) -> Activity:
    if present_ratio < thresholds.absent_present_ratio:
        return Activity.ABSENT
    if mean_motion is None:  # at the seat but the body could not be measured: do not call it inactive
        return Activity.IDLE
    if mean_motion >= thresholds.working_motion:
        return Activity.WORKING
    if mean_motion >= thresholds.idle_motion:
        return Activity.IDLE
    return Activity.INACTIVE
