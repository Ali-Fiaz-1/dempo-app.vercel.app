from dempo_ai.activity import Activity, ActivityThresholds, classify_minute, motion_score
from tests.helpers import UPRIGHT, person


def test_no_motion_without_a_previous_frame():
    assert motion_score(None, person()) is None


def test_still_person_has_no_motion_and_moving_hands_have_some():
    assert motion_score(person(), person()) == 0
    moved = {**UPRIGHT, "left_wrist": (40, 200), "right_wrist": (160, 200)}
    assert motion_score(person(), person(moved)) > 0.03  # hands moved about 0.5 shoulder widths


def test_motion_is_in_shoulder_widths_not_pixels():
    far, near = person(at=(0, 0)), person(at=(0, 0))
    assert abs(motion_score(far, near) - motion_score(near, far)) == 0
    shifted = person(at=(6, 0))  # the whole body 6 px right = 0.1 shoulder width (shoulders are 60 px apart)
    assert abs(motion_score(person(), shifted) - 0.1) < 1e-6


def test_minute_states_follow_annex_b():
    t = ActivityThresholds()
    assert classify_minute(0.4, 0.5, 0, t) == (Activity.ABSENT, 0)  # seen in under 50 % of the frames
    assert classify_minute(0.5, 0.06, 0, t) == (Activity.WORKING, 0)  # exactly 50 % is present
    assert classify_minute(1.0, 0.06, 7, t) == (Activity.WORKING, 0)  # moving ends a still streak
    assert classify_minute(1.0, 0.001, 0, t) == (Activity.WORKING, 1)  # one still minute is not Idle yet
    assert classify_minute(1.0, 0.001, 1, t) == (Activity.WORKING, 2)
    assert classify_minute(1.0, 0.001, 2, t) == (Activity.IDLE, 3)  # 3 still minutes in a row
    assert classify_minute(1.0, 0.001, 13, t) == (Activity.IDLE, 14)
    assert classify_minute(1.0, 0.001, 14, t) == (Activity.INACTIVE, 15)  # 15 still minutes in a row
    assert classify_minute(1.0, None, 5, t) == (Activity.IDLE, 5)  # not measurable: the streak neither grows nor breaks
    assert classify_minute(0.0, None, 20, t) == (Activity.ABSENT, 0)  # leaving the seat ends the streak


def test_limits_come_from_the_thresholds():
    t = ActivityThresholds(working_motion=0.1, idle_after_minutes=1, inactive_after_minutes=2)
    assert classify_minute(1.0, 0.05, 0, t) == (Activity.IDLE, 1)
    assert classify_minute(1.0, 0.05, 1, t) == (Activity.INACTIVE, 2)
