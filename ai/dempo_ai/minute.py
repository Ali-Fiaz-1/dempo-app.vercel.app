"""Per-minute results for one seat (Part 3.3).

Every analysed frame is added with `observe()`. When a minute is over, one summary event (`kind="minute"`) comes out:
the posture of the minute and the activity state. A quick `change` event comes out as soon as the seat's state changes
(sat down, left the seat, posture turned bad), so the live board does not wait for the end of the minute.
Only numbers are kept; no frame is stored (POST-07).
"""

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime

from dempo_ai.activity import Activity, ActivityThresholds, classify_minute, motion_score
from dempo_ai.events import PostureEvent
from dempo_ai.keypoints import PersonPose
from dempo_ai.posture import Posture, PostureResult


@dataclass(frozen=True)
class MinuteSettings:
    bad_posture_ratio: float = 0.6  # Annex B: a minute is "bad" when at least this share of its confident frames were bad
    min_confident_ratio: float = 0.5  # Annex B: "uncertain" when fewer than this share of the present frames were confident
    min_frames: int = 10  # a shorter leftover minute is dropped
    change_debounce_frames: int = 3  # a new state must hold this many frames before a change event is sent
    minute_seconds: int = 60


def _iso(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds")


@dataclass
class _Window:
    start: datetime
    frames: int = 0
    present: int = 0
    postures: Counter = field(default_factory=Counter)
    reasons: Counter = field(default_factory=Counter)
    confidences: list[float] = field(default_factory=list)
    leans: list[float] = field(default_factory=list)
    necks: list[float] = field(default_factory=list)
    motions: list[float] = field(default_factory=list)
    last_time: datetime | None = None


class SeatMonitor:
    def __init__(
        self, camera_id: str, zone_id: str | None, *, thresholds: ActivityThresholds = ActivityThresholds(),
        settings: MinuteSettings = MinuteSettings(), min_keypoint_confidence: float = 0.4,
    ):
        self.camera_id, self.zone_id = camera_id, zone_id
        self.thresholds, self.settings, self.min_kp = thresholds, settings, min_keypoint_confidence
        self._window: _Window | None = None
        self._previous: PersonPose | None = None
        self._last_motion: float | None = None
        self._announced: str | None = None  # the state the last change event announced
        self._candidate: str | None = None
        self._candidate_frames = 0
        self._still = 0  # still minutes in a row (Annex B: Idle after 3, Inactive after 15)
        self.last_mean_motion: float | None = None  # of the last closed minute, for the measurement tool

    # ------------------------------------------------------------------ frames

    def observe(self, now: datetime, person: PersonPose | None, result: PostureResult | None) -> list[PostureEvent]:
        events: list[PostureEvent] = []
        if self._window is not None and (now - self._window.start).total_seconds() >= self.settings.minute_seconds:
            events.extend(self._close())
        if self._window is None:
            self._window = _Window(start=now)
        window = self._window
        window.frames += 1
        window.last_time = now

        motion = motion_score(self._previous, person, self.min_kp) if person is not None else None
        self._previous = person
        if person is None:
            state = "absent"
        else:
            window.present += 1
            window.confidences.append(person.confidence)
            if result is not None:
                window.postures[result.posture.value] += 1
                window.reasons.update(re.sub(r"\s*\d+°", "", r) for r in result.reasons)  # "torso leaning 24°" -> "torso leaning"
                if result.torso_lean_deg is not None:
                    window.leans.append(result.torso_lean_deg)
                if result.neck_forward_ratio is not None:
                    window.necks.append(result.neck_forward_ratio)
            if motion is not None:
                window.motions.append(motion)
                self._last_motion = motion
            state = result.posture.value if result is not None else Posture.UNCERTAIN.value
        change = self._change(now, state, person, result)
        if change is not None:
            events.append(change)
        return events

    def flush(self) -> list[PostureEvent]:
        """The video ended or the service stops: send the minute so far if it has enough frames."""
        if self._window is None or self._window.frames < self.settings.min_frames:
            self._window = None
            return []
        return self._close()

    # ------------------------------------------------------------------ summaries

    def _close(self) -> list[PostureEvent]:
        w, self._window = self._window, None
        if w is None or w.frames == 0 or w.last_time is None:
            return []
        mean_motion = sum(w.motions) / len(w.motions) if w.motions else None
        self.last_mean_motion = mean_motion
        activity, self._still = classify_minute(w.present / w.frames, mean_motion, self._still, self.thresholds)
        if activity is Activity.ABSENT:
            posture, confidence, reasons = Posture.UNCERTAIN, 0.0, []
        else:
            clear = w.postures[Posture.GOOD.value] + w.postures[Posture.BAD.value]
            if clear == 0 or clear / w.present < self.settings.min_confident_ratio:
                posture, reasons = Posture.UNCERTAIN, []
            elif w.postures[Posture.BAD.value] / clear >= self.settings.bad_posture_ratio:
                posture, reasons = Posture.BAD, [r for r, _ in w.reasons.most_common(3)]
            else:
                posture, reasons = Posture.GOOD, []
            confidence = sum(w.confidences) / len(w.confidences) if w.confidences else 0.0
        return [PostureEvent(
            camera_id=self.camera_id, zone_id=self.zone_id, person_index=1, posture=posture.value, confidence=confidence,
            torso_lean_deg=sum(w.leans) / len(w.leans) if w.leans else None,
            neck_forward_ratio=sum(w.necks) / len(w.necks) if w.necks else None,
            reasons=reasons, activity=activity.value, kind="minute", frame_index=w.frames, captured_at=_iso(w.last_time),
        )]

    def _change(self, now: datetime, state: str, person: PersonPose | None, result: PostureResult | None) -> PostureEvent | None:
        if state == self._candidate:
            self._candidate_frames += 1
        else:
            self._candidate, self._candidate_frames = state, 1
        if self._candidate_frames < self.settings.change_debounce_frames or state == self._announced:
            return None
        self._announced = state
        if person is None:
            activity = Activity.ABSENT
        else:
            moving = self._last_motion is not None and self._last_motion >= self.thresholds.working_motion
            if moving or self._still < self.thresholds.idle_after_minutes:
                activity = Activity.WORKING
            else:
                activity = Activity.INACTIVE if self._still >= self.thresholds.inactive_after_minutes else Activity.IDLE
        return PostureEvent(
            camera_id=self.camera_id, zone_id=self.zone_id, person_index=1,
            posture=Posture.UNCERTAIN.value if person is None else (result.posture.value if result else Posture.UNCERTAIN.value),
            confidence=person.confidence if person is not None else 0.0,
            torso_lean_deg=result.torso_lean_deg if result else None, neck_forward_ratio=result.neck_forward_ratio if result else None,
            reasons=result.reasons if result else [], activity=activity.value, kind="change", captured_at=_iso(now),
        )
