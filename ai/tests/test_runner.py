"""The camera runner with a fake detector and a fake backend (no model, no network)."""

from dempo_ai.minute import MinuteSettings
from dempo_ai.runner import CameraRunner, Clock
from tests.helpers import blank_video, person

SEAT = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]  # the whole frame


class FakeSink:
    def __init__(self):
        self.events, self.beats, self.counts, self.alerts = [], [], [], []

    def send_batch(self, events):
        self.events += events
        return 200, "ok"

    def heartbeat(self, camera_id, frames, seconds, error=None):
        self.beats.append((camera_id, frames, seconds, error))
        return 200, "ok"

    def zone_alert(self, camera_id, zone_id, people):
        self.alerts.append((zone_id, people))
        return 200, "raised"

    def zone_count(self, camera_id, zone_id, entered, exited):
        self.counts.append((zone_id, entered, exited))
        return 200, "ok"


class Script:
    """Returns the next scripted list of people for each frame."""

    def __init__(self, frames):
        self.frames, self.n = frames, 0

    def detect(self, image):
        people = self.frames[min(self.n, len(self.frames) - 1)]
        self.n += 1
        return people


def camera(zones, frames_interval=1):
    return {"id": "cam1", "name": "Test cam", "source_type": "simulated", "simulated_source": "x.mp4", "stream_url": None,
            "frame_interval_seconds": frames_interval, "branch_id": "b1", "zones": zones}


def seat(has_employee=True):
    return {"id": "seat1", "name": "Seat", "zone_type": "work_seat", "polygon": SEAT, "has_employee": has_employee}


def run(tmp_path, cam, script, frames):
    sink = FakeSink()
    video = blank_video(tmp_path / "v.mp4", frames)
    runner = CameraRunner(cam, Script(script), sink, clock=Clock(fast=True, minutes=2), source=video, heartbeat_seconds=30,
                          minute_settings=MinuteSettings(min_frames=5))
    return runner.run(max_frames=frames), sink


def test_seat_results_and_heartbeats(tmp_path):
    moving = [[person(at=(8 if i % 2 else 0, 0), box=(60, 20, 140, 80))] for i in range(70)]
    stats, sink = run(tmp_path, camera([seat()]), moving, 70)
    assert stats.frames == 70
    minutes = [e for e in sink.events if e.kind == "minute"]
    assert minutes and minutes[0].zone_id == "seat1" and minutes[0].activity == "working"
    assert any(e.kind == "change" for e in sink.events)
    assert sink.beats and all(b[0] == "cam1" and b[3] is None for b in sink.beats)
    assert sum(b[1] for b in sink.beats) == 70  # every analysed frame is reported


def test_seat_without_an_employee_is_not_reported(tmp_path):
    _, sink = run(tmp_path, camera([seat(has_employee=False)]), [[]], 20)
    assert sink.events == []


def test_door_counts_are_sent(tmp_path):
    door = {"id": "door1", "name": "Door", "zone_type": "entry_exit", "polygon": SEAT, "has_employee": False}
    walkers = [[person(box=(80, 10 + i * 6, 120, 30 + i * 6))] for i in range(10)] + [[]] * 6
    stats, sink = run(tmp_path, camera([door]), walkers, 16)
    assert sink.counts == [("door1", 1, 0)] and stats.counts == 1
    assert sink.events == []


def test_a_missing_video_reports_the_error_in_a_heartbeat(tmp_path):
    import pytest

    from dempo_ai.camera import CameraError

    sink = FakeSink()
    runner = CameraRunner(camera([seat()]), Script([[]]), sink, source=str(tmp_path / "nope.mp4"))
    with pytest.raises(CameraError):
        runner.run(max_frames=5)
    assert sink.beats and sink.beats[0][3]


def test_default_thresholds_are_in_the_right_places():
    runner = CameraRunner(camera([]), Script([[]]), FakeSink(), source="x.mp4")
    assert runner.posture.max_torso_lean_deg == 20 and runner.posture.max_neck_deg == 30
    assert runner.minute_settings.bad_posture_ratio == 0.6 and runner.thresholds.absent_present_ratio == 0.5


FORWARD = {  # head about 34 degrees forward: bad under the Desk limit (30), good under 40
    "nose": (140, 60), "left_ear": (130, 60), "right_ear": (150, 60),
    "left_shoulder": (70, 120), "right_shoulder": (130, 120), "left_elbow": (60, 180), "right_elbow": (140, 180),
    "left_wrist": (80, 220), "right_wrist": (120, 220), "left_hip": (75, 260), "right_hip": (125, 260),
}


def profile(**kw):
    return {"name": "Test", "max_neck_deg": 30, "max_torso_lean_deg": 20, "max_shoulder_tilt_deg": 10, "movement_limit": 0.03,
            "idle_after_minutes": 3, "inactive_after_minutes": 15, **kw}


def seat_minutes(tmp_path, seat_profile):
    frames = [[person(FORWARD, at=(8 if i % 2 else 0, 0), box=(60, 20, 140, 80))] for i in range(70)]
    _, sink = run(tmp_path, camera([{**seat(), "profile": seat_profile}]), frames, 70)
    return [e for e in sink.events if e.kind == "minute"]


def test_changing_the_profile_changes_the_result_on_the_same_clip(tmp_path):
    """POST-04 acceptance test."""
    assert seat_minutes(tmp_path, None)[0].posture == "bad"  # no profile: the service defaults (Annex B)
    assert seat_minutes(tmp_path, profile())[0].posture == "bad"
    assert seat_minutes(tmp_path, profile(max_neck_deg=40))[0].posture == "good"
    assert seat_minutes(tmp_path, profile(movement_limit=0.5))[0].activity == "working"  # one still minute is not Idle yet
    assert seat_minutes(tmp_path, profile(movement_limit=0.5, idle_after_minutes=1, inactive_after_minutes=2))[0].activity == "idle"


def test_new_profiles_apply_to_running_seats_and_keep_their_state():
    runner = CameraRunner(camera([{**seat(), "profile": profile()}]), Script([[]]), FakeSink(), source="x.mp4")
    zone, monitor = runner.seats["seat1"]
    monitor._still = 7
    assert runner.apply_profiles(camera([{**seat(), "profile": profile()}])) == 0  # nothing changed
    assert runner.apply_profiles(camera([{**seat(), "profile": profile(max_neck_deg=45, movement_limit=0.08)}])) == 1
    assert runner.seat_posture["seat1"].max_neck_deg == 45 and monitor.thresholds.working_motion == 0.08
    assert runner.seats["seat1"][1] is monitor and monitor._still == 7


def test_the_service_refreshes_profiles_from_the_backend():
    from dempo_ai.run import refresh_profiles

    runner = CameraRunner(camera([{**seat(), "profile": profile()}]), Script([[]]), FakeSink(), source="x.mp4")

    class Backend:
        def __init__(self, answer):
            self.answer = answer

        def cameras(self):
            if isinstance(self.answer, Exception):
                raise self.answer
            return self.answer

    assert refresh_profiles(Backend([camera([{**seat(), "profile": profile(max_torso_lean_deg=30)}])]), {"cam1": runner}) == 1
    assert runner.seat_posture["seat1"].max_torso_lean_deg == 30
    assert refresh_profiles(Backend(ConnectionError("backend away")), {"cam1": runner}) == 0  # never crashes the service


def restricted():
    return {"id": "rz1", "name": "Server room", "zone_type": "restricted", "polygon": SEAT, "has_employee": False}


def test_restricted_zone_alert_needs_three_frames_in_a_row_and_is_quiet_after(tmp_path):
    visitor = [person(box=(60, 20, 140, 80))]
    frames = [visitor, [], visitor, visitor] + [visitor] * 20  # a one-frame walk past, a gap, then someone stays
    stats, sink = run(tmp_path, camera([restricted()]), frames, 24)
    assert sink.alerts == [("rz1", 1)] and stats.zone_alerts == 1  # one alert; the 60 s cooldown covers the rest of the 24 s


def test_nobody_in_the_restricted_zone_means_no_alert(tmp_path):
    _, sink = run(tmp_path, camera([restricted()]), [[]], 20)
    assert sink.alerts == []
