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


def test_minute_states():
    t = ActivityThresholds()
    assert classify_minute(0.1, 0.5, t) is Activity.ABSENT
    assert classify_minute(1.0, 0.06, t) is Activity.WORKING
    assert classify_minute(1.0, 0.015, t) is Activity.IDLE
    assert classify_minute(1.0, 0.001, t) is Activity.INACTIVE
    assert classify_minute(1.0, None, t) is Activity.IDLE  # not measurable is never "inactive"
    assert classify_minute(0.2, 0.06, t) is Activity.WORKING  # exactly at the limit is present
