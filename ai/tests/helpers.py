"""Hand-made people and a tiny video file for tests (no model needed)."""

from pathlib import Path

import cv2
import numpy as np

from dempo_ai.keypoints import KEYPOINT_NAMES, Keypoint, PersonPose

UPRIGHT = {
    "nose": (100, 50), "left_ear": (90, 60), "right_ear": (110, 60),
    "left_shoulder": (70, 120), "right_shoulder": (130, 120), "left_elbow": (60, 180), "right_elbow": (140, 180),
    "left_wrist": (80, 220), "right_wrist": (120, 220), "left_hip": (75, 260), "right_hip": (125, 260),
}
LEANING = {**UPRIGHT, "left_ear": (160, 70), "right_ear": (180, 70), "nose": (170, 80)}  # head pushed forward


def person(points=None, *, at=(0, 0), confidence=0.9, box=None) -> PersonPose:
    """A person from named points, moved by `at` pixels. The box is placed around the points unless given."""
    points = points or UPRIGHT
    moved = {n: (x + at[0], y + at[1]) for n, (x, y) in points.items()}
    keypoints = [Keypoint(*moved[n], 0.9) if n in moved else Keypoint(0.0, 0.0, 0.0) for n in KEYPOINT_NAMES]
    xs, ys = [p[0] for p in moved.values()], [p[1] for p in moved.values()]
    return PersonPose(box=box or (min(xs) - 10, min(ys) - 10, max(xs) + 10, max(ys) + 10), confidence=confidence, keypoints=keypoints)


def blank_video(path: Path, frames: int, size=(200, 100), fps: int = 1) -> str:
    """A video of black frames; one frame per second at fps=1."""
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)
    for _ in range(frames):
        writer.write(np.zeros((size[1], size[0], 3), dtype=np.uint8))
    writer.release()
    return str(path)
