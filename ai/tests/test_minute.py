from datetime import UTC, datetime, timedelta

from dempo_ai.minute import MinuteSettings, SeatMonitor
from dempo_ai.posture import classify
from tests.helpers import LEANING, UPRIGHT, person

T0 = datetime(2026, 12, 16, 9, 0, tzinfo=UTC)


def feed(monitor, frames):
    """frames: list of person-or-None, one per second."""
    events = []
    for i, p in enumerate(frames):
        events += monitor.observe(T0 + timedelta(seconds=i), p, classify(p) if p else None)
    return events


def wiggle(points, n, amount=8):
    """A person who moves a little every frame."""
    return [person(points, at=(amount if i % 2 else 0, 0)) for i in range(n)]


def minutes(events):
    return [e for e in events if e.kind == "minute"]


def test_a_working_minute_is_one_event_with_good_posture():
    m = SeatMonitor("cam", "zone")
    events = feed(m, wiggle(UPRIGHT, 61))
    [minute] = minutes(events)
    assert minute.posture == "good" and minute.activity == "working" and minute.zone_id == "zone" and minute.confidence > 0.8


def test_a_minute_with_head_forward_is_bad_and_says_why():
    m = SeatMonitor("cam", "zone")
    [minute] = minutes(feed(m, wiggle(LEANING, 61)))
    assert minute.posture == "bad" and "head pushed forward" in minute.reasons


def test_empty_seat_is_an_absent_minute():
    m = SeatMonitor("cam", "zone")
    [minute] = minutes(feed(m, [None] * 61))
    assert minute.activity == "absent" and minute.posture == "uncertain" and minute.confidence == 0


def test_a_frozen_person_is_inactive():
    m = SeatMonitor("cam", "zone")
    [minute] = minutes(feed(m, [person()] * 61))
    assert minute.activity == "inactive" and minute.posture == "good"


def test_leaving_for_most_of_the_minute_is_absent_and_small_gaps_are_not():
    m = SeatMonitor("cam", "z")
    mostly_gone = wiggle(UPRIGHT, 8) + [None] * 53
    assert minutes(feed(m, mostly_gone))[0].activity == "absent"
    m2 = SeatMonitor("cam", "z")
    short_gap = wiggle(UPRIGHT, 25) + [None] * 5 + wiggle(UPRIGHT, 31)
    assert minutes(feed(m2, short_gap))[0].activity == "working"


def test_change_events_are_debounced_and_come_before_the_minute_ends():
    m = SeatMonitor("cam", "z")
    events = feed(m, wiggle(UPRIGHT, 5) + [None] * 5)
    changes = [e for e in events if e.kind == "change"]
    assert [c.activity for c in changes] == ["working", "absent"] or [c.activity for c in changes] == ["idle", "absent"]
    assert not minutes(events)  # the minute is not over yet
    assert changes[-1].posture == "uncertain"


def test_a_blip_of_one_frame_sends_nothing():
    m = SeatMonitor("cam", "z")
    events = feed(m, wiggle(UPRIGHT, 6) + [None] + wiggle(UPRIGHT, 6))
    assert [e.activity for e in events if e.kind == "change"][-1] != "absent"


def test_flush_sends_the_partial_minute_only_when_it_has_enough_frames():
    short, long = SeatMonitor("cam", "z"), SeatMonitor("cam", "z")
    feed(short, wiggle(UPRIGHT, 5))
    feed(long, wiggle(UPRIGHT, 30))
    assert short.flush() == []
    [event] = long.flush()
    assert event.kind == "minute" and event.activity == "working"


def test_settings_can_change_the_minute_length():
    m = SeatMonitor("cam", "z", settings=MinuteSettings(minute_seconds=10, min_frames=3))
    assert len(minutes(feed(m, wiggle(UPRIGHT, 12)))) == 1


def test_reasons_of_a_minute_do_not_carry_degrees():
    from dempo_ai.posture import Posture, PostureResult
    m = SeatMonitor("cam", "z")
    events = []
    for i in range(61):
        result = PostureResult(Posture.BAD, 25.0, 0.1, ["torso leaning 25°"])
        events += m.observe(T0 + timedelta(seconds=i), person(at=(8 if i % 2 else 0, 0)), result)
    [minute] = minutes(events)
    assert minute.reasons == ["torso leaning"]
