"""Activity state per minute (Annex B.2): Working, Idle, Inactive or Absent.

- Present: the person is at the seat in at least `absent_present_ratio` (50 %) of the minute's frames; else Absent.
- Movement: the average movement of the upper body (nose, shoulders, elbows, wrists) between frames, in shoulder widths,
  so it does not depend on how far the camera is. A minute is "moving" when it is at least `working_motion` (the
  movement limit, a profile setting).
- Working: present and moving. Idle: present with no movement for `idle_after_minutes` (3) minutes in a row.
  Inactive: no movement for `inactive_after_minutes` (15) minutes in a row. A still minute before those limits stays
  Working. ("Absent beyond the break allowance" also counts as Inactive in Annex B; the backend's attendance rules handle it.)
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
    absent_present_ratio: float = 0.5
    working_motion: float = 0.03  # the movement limit, shoulder widths per frame
    idle_after_minutes: int = 3
    inactive_after_minutes: int = 15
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


def is_moving(mean_motion: float | None, thresholds: ActivityThresholds = ActivityThresholds()) -> bool | None:
    """True or False for a minute's average movement; None when the body could not be measured."""
    return None if mean_motion is None else mean_motion >= thresholds.working_motion


def classify_minute(
    present_ratio: float, mean_motion: float | None, still_before: int = 0, thresholds: ActivityThresholds = ActivityThresholds(),
) -> tuple[Activity, int]:
    """The minute's state and the number of still minutes in a row up to and including this one.

    `still_before` is the count returned for the previous minute. Leaving the seat ends a still streak; a minute whose
    movement cannot be measured neither breaks nor extends it."""
    if present_ratio < thresholds.absent_present_ratio:
        return Activity.ABSENT, 0
    moving = is_moving(mean_motion, thresholds)
    if moving:
        return Activity.WORKING, 0
    still = still_before + (0 if moving is None else 1)
    if still >= thresholds.inactive_after_minutes:
        return Activity.INACTIVE, still
    if still >= thresholds.idle_after_minutes:
        return Activity.IDLE, still
    return Activity.WORKING, still
