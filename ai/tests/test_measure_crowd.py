from dempo_ai.config import Settings
from dempo_ai.keypoints import KEYPOINT_NAMES, Keypoint, PersonPose
from dempo_ai.measure_crowd import head_point, match


def person(x, y, confidence=0.9):
    return PersonPose(box=(x - 20, y - 10, x + 20, y + 90), confidence=0.9, keypoints=[Keypoint(x, y, confidence) for _ in KEYPOINT_NAMES])


def test_each_person_is_matched_once_to_the_nearest_label():
    labels = [{"x": 100, "y": 100}, {"x": 120, "y": 100}, {"x": 500, "y": 100}]
    assert match(labels, [person(119, 100), person(300, 100)]) == {1: 0}  # one person cannot count for two labels
    assert match(labels, [person(119, 100), person(101, 100), person(505, 100)]) == {0: 1, 1: 0, 2: 2}


def test_without_a_visible_face_the_top_of_the_box_is_the_head():
    assert head_point(person(100, 100, confidence=0.1)) == (100, 105)


def test_the_large_picture_size_is_the_default(monkeypatch):
    monkeypatch.delenv("POSE_IMAGE_SIZE", raising=False)
    assert Settings(_env_file=None).pose_image_size == 1280
