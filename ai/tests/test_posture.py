"""Posture rules on hand-made keypoints (no model needed)."""

from dempo_ai.keypoints import KEYPOINT_NAMES, Keypoint, PersonPose
from dempo_ai.posture import Posture, classify, neck_forward_ratio, torso_lean_degrees


def make_person(points: dict[str, tuple[float, float]], confidence: float = 0.9, kp_conf: float = 0.9) -> PersonPose:
    keypoints = [Keypoint(*points.get(name, (0.0, 0.0)), kp_conf if name in points else 0.0) for name in KEYPOINT_NAMES]
    return PersonPose(box=(0, 0, 200, 400), confidence=confidence, keypoints=keypoints)


UPRIGHT = {
    "left_ear": (90, 60), "right_ear": (110, 60),
    "left_shoulder": (70, 120), "right_shoulder": (130, 120),
    "left_hip": (75, 260), "right_hip": (125, 260),
}


def shifted(points, **moves):
    out = dict(points)
    for name, (dx, dy) in moves.items():
        x, y = out[name]
        out[name] = (x + dx, y + dy)
    return out


def test_upright_is_good():
    person = make_person(UPRIGHT)
    result = classify(person)
    assert result.posture == Posture.GOOD
    assert torso_lean_degrees(person) < 1
    assert neck_forward_ratio(person) < 0.05


def test_leaning_torso_is_bad():
    leaning = shifted(UPRIGHT, left_shoulder=(70, 0), right_shoulder=(70, 0), left_ear=(70, 0), right_ear=(70, 0))
    result = classify(make_person(leaning))
    assert result.posture == Posture.BAD
    assert any("torso" in r for r in result.reasons)


def test_head_forward_is_bad():
    forward = shifted(UPRIGHT, left_ear=(40, 0), right_ear=(40, 0))
    result = classify(make_person(forward))
    assert result.posture == Posture.BAD
    assert "head pushed forward" in result.reasons


def test_low_confidence_is_uncertain():
    assert classify(make_person(UPRIGHT, confidence=0.3)).posture == Posture.UNCERTAIN


def test_hidden_keypoints_are_uncertain():
    assert classify(make_person(UPRIGHT, kp_conf=0.2)).posture == Posture.UNCERTAIN


def test_hips_hidden_uses_neck_only():
    no_hips = {k: v for k, v in UPRIGHT.items() if "hip" not in k}
    result = classify(make_person(no_hips))
    assert result.posture == Posture.GOOD
    assert result.torso_lean_deg is None
