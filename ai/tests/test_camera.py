"""Simulated camera: frame sampling by interval and looping (CAM-04, CAM-05)."""

import cv2
import numpy as np
import pytest

from dempo_ai.camera import CameraError, VideoCamera


@pytest.fixture()
def clip(tmp_path):
    path = tmp_path / "clip.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10, (64, 48))
    for i in range(30):  # 3 seconds at 10 fps
        writer.write(np.full((48, 64, 3), i * 8, dtype=np.uint8))
    writer.release()
    return str(path)


def test_samples_one_frame_per_interval(clip):
    frames = list(VideoCamera(clip, frame_interval=1.0, loop=False).frames())
    assert [f.index for f in frames] == [0, 1, 2]
    assert [f.timestamp for f in frames] == [0.0, 1.0, 2.0]


def test_loops_like_a_live_camera(clip):
    frames = list(VideoCamera(clip, frame_interval=1.0, loop=True).frames(max_frames=7))
    assert len(frames) == 7
    assert frames[-1].timestamp == 6.0


def test_interval_limits(clip):
    with pytest.raises(ValueError):
        VideoCamera(clip, frame_interval=11)


def test_missing_file():
    with pytest.raises(CameraError):
        VideoCamera("does-not-exist.mp4")
