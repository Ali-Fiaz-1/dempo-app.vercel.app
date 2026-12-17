"""Runs one camera: frames in, per-minute results, heartbeats and entry/exit counts out (Part 3.3)."""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Protocol

from dempo_ai.activity import ActivityThresholds
from dempo_ai.camera import CameraError, VideoCamera
from dempo_ai.config import settings
from dempo_ai.events import PostureEvent
from dempo_ai.keypoints import PersonPose
from dempo_ai.minute import MinuteSettings, SeatMonitor
from dempo_ai.posture import PostureThresholds, classify
from dempo_ai.tracker import SimpleTracker
from dempo_ai.zones import EntryExitCounter, RestrictedZoneWatcher, Zone, best_in_zone

log = logging.getLogger("dempo_ai")


class Detector(Protocol):
    def detect(self, image) -> list[PersonPose]: ...


class Sink(Protocol):
    def send_batch(self, events: list[PostureEvent]) -> tuple[int, str]: ...
    def heartbeat(self, camera_id: str, frames_analysed: int, period_seconds: float, error: str | None = None) -> tuple[int, str]: ...
    def zone_count(self, camera_id: str, zone_id: str, entered: int, exited: int) -> tuple[int, str]: ...
    def zone_alert(self, camera_id: str, zone_id: str, people: int) -> tuple[int, str]: ...


class Clock:
    """Real time, or (fast mode) a pretend clock that runs `frame interval` seconds per frame so a demo
    can play many minutes of a clip in a few seconds. In fast mode the pretend minutes end "now"."""

    def __init__(self, fast: bool = False, minutes: float = 10):
        self.fast = fast
        self._real_start = time.monotonic()
        self._start = datetime.now(UTC) - (timedelta(minutes=minutes) if fast else timedelta())

    def at(self, frame_seconds: float) -> datetime:
        return self._start + timedelta(seconds=frame_seconds) if self.fast else datetime.now(UTC)

    def pace(self, frame_seconds: float) -> None:
        """Files are read as fast as possible; in real time wait until the frame's moment."""
        if not self.fast:
            delay = self._real_start + frame_seconds - time.monotonic()
            if delay > 0:
                time.sleep(delay)


@dataclass
class RunStats:
    frames: int = 0
    events: int = 0
    counts: int = 0
    zone_alerts: int = 0
    errors: int = 0


def source_of(camera: dict) -> str:
    if camera["source_type"] == "rtsp":
        return camera["stream_url"]
    name = camera["simulated_source"]
    path = Path(name)
    return str(path if path.is_absolute() else settings.samples_dir / name)


def limits_for(
    profile: dict | None, activity: ActivityThresholds, posture: PostureThresholds,
) -> tuple[ActivityThresholds, PostureThresholds]:
    """A seat's limits: the service defaults, overridden by the seat employee's threshold profile when there is one."""
    if not profile:
        return activity, posture
    return (
        replace(activity, working_motion=profile["movement_limit"], idle_after_minutes=profile["idle_after_minutes"],
                inactive_after_minutes=profile["inactive_after_minutes"]),
        replace(posture, max_neck_deg=profile["max_neck_deg"], max_torso_lean_deg=profile["max_torso_lean_deg"],
                max_shoulder_tilt_deg=profile["max_shoulder_tilt_deg"]),
    )


class CameraRunner:
    def __init__(
        self, camera: dict, detector: Detector, sink: Sink, *, clock: Clock | None = None,
        thresholds: ActivityThresholds | None = None, minute_settings: MinuteSettings | None = None,
        posture: PostureThresholds | None = None, source: str | None = None,
        heartbeat_seconds: float | None = None, stop: Callable[[], bool] = lambda: False,
    ):
        self.camera, self.detector, self.sink = camera, detector, sink
        self.clock = clock or Clock()
        self.thresholds = thresholds or ActivityThresholds(
            absent_present_ratio=settings.absent_present_ratio, working_motion=settings.working_motion,
            idle_after_minutes=settings.idle_after_minutes, inactive_after_minutes=settings.inactive_after_minutes,
        )
        self.minute_settings = minute_settings or MinuteSettings(bad_posture_ratio=settings.bad_posture_ratio)
        self.posture = posture or PostureThresholds(
            min_person_confidence=settings.min_person_confidence, min_keypoint_confidence=settings.min_keypoint_confidence
        )
        self.source = source or source_of(camera)
        self.heartbeat_seconds = heartbeat_seconds if heartbeat_seconds is not None else settings.heartbeat_seconds
        self.stop = stop
        self.stats = RunStats()
        zones = [Zone.from_api(z) for z in camera["zones"]]
        min_kp = settings.min_keypoint_confidence
        self.seats: dict[str, tuple[Zone, SeatMonitor]] = {}
        self.seat_posture: dict[str, PostureThresholds] = {}
        for z in zones:
            if z.zone_type == "work_seat" and z.has_employee:
                activity, self.seat_posture[z.id] = limits_for(z.profile, self.thresholds, self.posture)
                self.seats[z.id] = (z, SeatMonitor(camera["id"], z.id, thresholds=activity, settings=self.minute_settings,
                                                   min_keypoint_confidence=min_kp))
        self.doors = [EntryExitCounter(z) for z in zones if z.zone_type == "entry_exit"]
        self.restricted = [RestrictedZoneWatcher(z, settings.restricted_frames, settings.restricted_cooldown_seconds)
                           for z in zones if z.zone_type == "restricted"]
        self.tracker = SimpleTracker()

    def apply_profiles(self, camera: dict) -> int:
        """New limits from the backend (POST-04) for the seats already running; their minute and still-streak state
        is kept. Returns how many seats changed. New or removed zones need a restart of the camera."""
        changed = 0
        for data in camera.get("zones", []):
            if data["id"] not in self.seats:
                continue
            zone, monitor = self.seats[data["id"]]
            profile = data.get("profile")
            if profile == zone.profile:
                continue
            self.seats[zone.id] = (replace(zone, profile=profile), monitor)
            monitor.thresholds, self.seat_posture[zone.id] = limits_for(profile, self.thresholds, self.posture)
            changed += 1
        return changed

    # ------------------------------------------------------------------ one pass over the frames

    def run(self, max_frames: int | None = None) -> RunStats:
        beat_frames, beat_start, minute_mark = 0, 0.0, 0.0
        last_frame_time = 0.0
        try:
            camera = VideoCamera(self.source, frame_interval=float(self.camera["frame_interval_seconds"]))
            for frame in camera.frames(max_frames=max_frames):
                if self.stop():
                    break
                self.clock.pace(frame.timestamp)
                now = self.clock.at(frame.timestamp)
                self._analyse(frame.image, now, frame.timestamp)
                self.stats.frames += 1
                beat_frames += 1
                last_frame_time = frame.timestamp
                if frame.timestamp - beat_start >= self.heartbeat_seconds:
                    self._heartbeat(beat_frames, frame.timestamp - beat_start)
                    beat_frames, beat_start = 0, frame.timestamp
                if frame.timestamp - minute_mark >= 60:
                    self._send_counts()
                    minute_mark = frame.timestamp
        except CameraError as error:
            self.stats.errors += 1
            self._heartbeat(0, max(1.0, last_frame_time - beat_start), error=str(error))
            raise
        finally:
            self._finish(beat_frames, max(1.0, last_frame_time - beat_start))
        return self.stats

    def _analyse(self, image, now: datetime, video_time: float = 0.0) -> None:
        height, width = image.shape[:2]
        people = self.detector.detect(image)
        events: list[PostureEvent] = []
        for zone, monitor in self.seats.values():
            person = best_in_zone(people, zone, width, height)
            posture = self.seat_posture[zone.id]
            events.extend(monitor.observe(now, person, classify(person, posture) if person is not None else None))
        if self.doors:
            tracks = self.tracker.update(people, width)
            for door in self.doors:
                door.update(tracks, width, height)
        for watcher in self.restricted:
            people_inside = watcher.update(people, width, height, video_time)
            if people_inside:
                code, message = self.sink.zone_alert(self.camera["id"], watcher.zone.id, people_inside)
                if code == 200:
                    self.stats.zone_alerts += 1
                else:
                    self.stats.errors += 1
                    log.warning("%s: zone alert answered %s: %s", self.camera["name"], code, message)
        self._send(events)

    # ------------------------------------------------------------------ sending

    def _send(self, events: list[PostureEvent]) -> None:
        if not events:
            return
        code, message = self.sink.send_batch(events)
        if code == 200:
            self.stats.events += len(events)
        else:
            self.stats.errors += 1
            log.warning("%s: backend answered %s: %s", self.camera["name"], code, message)

    def _heartbeat(self, frames: int, seconds: float, error: str | None = None) -> None:
        code, message = self.sink.heartbeat(self.camera["id"], frames, max(1.0, seconds), error)
        if code != 200:
            log.warning("%s: heartbeat answered %s: %s", self.camera["name"], code, message)

    def _send_counts(self) -> None:
        for door in self.doors:
            entered, exited = door.take()
            if entered or exited:
                code, _ = self.sink.zone_count(self.camera["id"], door.zone.id, entered, exited)
                if code == 200:
                    self.stats.counts += 1

    def _finish(self, beat_frames: int, seconds: float) -> None:
        for _, monitor in self.seats.values():
            self._send(monitor.flush())
        for door in self.doors:
            door.flush()
        self._send_counts()
        if beat_frames:
            self._heartbeat(beat_frames, seconds)
