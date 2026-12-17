"""Camera sources.

- Simulated camera (CAM-04): a video file played in a loop as if it were a live camera.
- IP camera: an RTSP address (rtsp://...). Webcam: a device number such as 0.
Frames are sampled every `frame_interval` seconds (CAM-05) and are never stored (POST-07).
"""

import os
import re
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

# IP cameras: ask FFmpeg for RTSP over TCP. The default (UDP) drops packets on many office networks and gives grey or smeared pictures.
# Must be set before the first VideoCapture is created.
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")

import cv2  # noqa: E402
import numpy as np  # noqa: E402

STREAM_SCHEMES = ("rtsp://", "rtsps://", "rtmp://", "http://", "https://", "udp://", "tcp://")
OPEN_TIMEOUT_MS = 10_000  # a camera that does not answer is reported after this long instead of hanging
READ_TIMEOUT_MS = 10_000
STALL_SECONDS = 20.0  # no new picture for this long: the camera is frozen or the network is gone


def redact(text: str) -> str:
    """rtsp://user:secret@host -> rtsp://user:***@host. Camera passwords must never reach a log, the server or the screen."""
    return re.sub(r"(?i)((?:rtsps?|rtmp|https?|udp|tcp)://[^:/@\s]*:)[^/\s]*@", r"\1***@", text)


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
        self.is_file = isinstance(source, str) and not source.lower().startswith(STREAM_SCHEMES)
        self.loop = loop and self.is_file
        if self.is_file and not Path(source).exists():
            raise CameraError(f"Video file not found: {source}")

    @property
    def label(self) -> str:
        """The source for messages, with any password hidden."""
        return redact(str(self.source))

    def _open(self) -> cv2.VideoCapture:
        if self.is_file or isinstance(self.source, int):
            capture = cv2.VideoCapture(self.source)
        else:
            timeouts = [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, OPEN_TIMEOUT_MS, cv2.CAP_PROP_READ_TIMEOUT_MSEC, READ_TIMEOUT_MS]
            capture = cv2.VideoCapture(self.source, cv2.CAP_FFMPEG, timeouts)
        if not capture.isOpened():
            raise CameraError(
                f"Cannot open camera source {self.label}. Check the address, user name and password, that the camera is on "
                "and on the same network, and that RTSP is switched on in the camera."
            )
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
        """A reader thread always keeps the newest picture, so a slow analysis never works on old frames and a dead camera is noticed."""
        reader = _LatestFrame(capture)
        reader.start()
        start = time.monotonic()
        next_due, last_new, last_seq, emitted = start, start, 0, 0
        try:
            while max_frames is None or emitted < max_frames:
                time.sleep(min(0.05, max(0.0, next_due - time.monotonic())))
                now = time.monotonic()
                image, seq, error = reader.latest()
                if seq == last_seq:  # nothing new since the last picture we used
                    if error:
                        raise CameraError(f"Camera stopped sending frames: {self.label}. {error}")
                    if now - last_new > STALL_SECONDS:
                        raise CameraError(f"No new picture from the camera for {int(STALL_SECONDS)} seconds: {self.label}")
                    continue
                last_new = now
                if now >= next_due:
                    last_seq = seq
                    yield Frame(index=emitted, timestamp=now - start, image=image)
                    emitted += 1
                    next_due = now + self.frame_interval
        finally:
            reader.stop()


class _LatestFrame(threading.Thread):
    """Reads the camera as fast as it sends and keeps only the newest picture."""

    def __init__(self, capture: cv2.VideoCapture):
        super().__init__(daemon=True, name="camera-reader")
        self._capture, self._lock, self._stop_flag = capture, threading.Lock(), threading.Event()
        self._image, self._seq, self._error = None, 0, None

    def run(self) -> None:
        while not self._stop_flag.is_set():
            try:
                ok, image = self._capture.read()
            except Exception as error:  # noqa: BLE001 - any decoder failure means the camera is not usable
                with self._lock:
                    self._error = f"({type(error).__name__})"
                return
            if not ok:
                with self._lock:
                    self._error = "The connection was lost or the camera stopped answering."
                return
            with self._lock:
                self._image, self._seq = image, self._seq + 1

    def latest(self):
        with self._lock:
            return self._image, self._seq, self._error

    def stop(self) -> None:
        self._stop_flag.set()
