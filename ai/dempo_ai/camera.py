"""Camera sources.

- Simulated camera (CAM-04): a video file played in a loop as if it were a live camera.
- IP camera: an RTSP address (rtsp://...). Webcam: a device number such as 0.
Frames are sampled every `frame_interval` seconds (CAM-05) and are never stored (POST-07).
"""

import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


@dataclass(frozen=True)
class Frame:
    index: int  # number of the analysed frame, from 0
    timestamp: float  # seconds since the camera started
    image: np.ndarray


class CameraError(RuntimeError):
    pass


class VideoCamera:
    def __init__(self, source: str | int, *, frame_interval: float = 1.0, loop: bool = True):
        if not 0.1 <= frame_interval <= 10:
            raise ValueError("frame_interval must be between 0.1 and 10 seconds")
        self.source = source
        self.frame_interval = frame_interval
        self.is_file = isinstance(source, str) and not source.lower().startswith(("rtsp://", "http://", "https://"))
        self.loop = loop and self.is_file
        if self.is_file and not Path(source).exists():
            raise CameraError(f"Video file not found: {source}")

    def _open(self) -> cv2.VideoCapture:
        capture = cv2.VideoCapture(self.source)
        if not capture.isOpened():
            raise CameraError(f"Cannot open camera source: {self.source}")
        return capture

    def frames(self, max_frames: int | None = None) -> Iterator[Frame]:
        """Yield one frame per interval. Files use video time; live sources use wall-clock time."""
        capture = self._open()
        try:
            yield from (self._file_frames(capture, max_frames) if self.is_file else self._live_frames(capture, max_frames))
        finally:
            capture.release()

    def _file_frames(self, capture: cv2.VideoCapture, max_frames: int | None) -> Iterator[Frame]:
        fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
        step = max(1, round(fps * self.frame_interval))
        emitted = 0
        position = 0  # frame number inside the current pass of the file
        elapsed = 0.0
        while max_frames is None or emitted < max_frames:
            ok, image = capture.read()
            if not ok:
                if not self.loop or position == 0:
                    return
                capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
                position = 0
                continue
            if position % step == 0:
                yield Frame(index=emitted, timestamp=elapsed, image=image)
                emitted += 1
                elapsed += self.frame_interval
            position += 1

    def _live_frames(self, capture: cv2.VideoCapture, max_frames: int | None) -> Iterator[Frame]:
        start = time.monotonic()
        next_due = start
        emitted = 0
        while max_frames is None or emitted < max_frames:
            ok, image = capture.read()
            if not ok:
                raise CameraError(f"Camera stopped sending frames: {self.source}")
            now = time.monotonic()
            if now >= next_due:
                yield Frame(index=emitted, timestamp=now - start, image=image)
                emitted += 1
                next_due = now + self.frame_interval
