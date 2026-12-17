"""Run the AI service against the backend: every active camera, per-minute results, heartbeats and door counts.

Examples:
  python -m dempo_ai.run                         # real time, all cameras, until stopped (Ctrl+C)
  python -m dempo_ai.run --fast --minutes 10     # demo: play 10 video minutes per camera in a few seconds
  python -m dempo_ai.run --camera "Lahore"       # only cameras whose name contains this text

Needs the backend address and the service token (SERVICE_TOKEN here = AI_SERVICE_TOKEN there) in ai/.env or the
environment. Simulated cameras read the video file named in the camera from ai/samples/. No frame is stored,
except one picture on request (Cameras > Zones > Get picture) so zones can be drawn.
"""

import argparse
import logging
import threading
import time

import cv2

from dempo_ai.camera import CameraError, VideoCamera
from dempo_ai.config import settings
from dempo_ai.events import BackendError, BackendSink
from dempo_ai.runner import CameraRunner, Clock

log = logging.getLogger("dempo_ai")


class LockedDetector:
    """One model shared by all camera threads; only one frame is analysed at a time."""

    def __init__(self, detector):
        self._detector, self._lock = detector, threading.Lock()

    def detect(self, image):
        with self._lock:
            return self._detector.detect(image)


def run_camera(camera: dict, detector, sink: BackendSink, args, stop: threading.Event, runners: dict | None = None) -> None:
    clock = Clock(fast=args.fast, minutes=args.minutes)
    max_frames = int(args.minutes * 60 / camera["frame_interval_seconds"]) if args.fast else None
    runners = runners if runners is not None else {}
    while not stop.is_set():
        latest = runners.get(camera["id"])
        runner = CameraRunner(latest.camera if latest else camera, detector, sink, clock=clock, stop=stop.is_set)
        runners[camera["id"]] = runner
        try:
            stats = runner.run(max_frames=max_frames)
            log.info("%s: %s frames, %s events, %s door counts", camera["name"], stats.frames, stats.events, stats.counts)
        except Exception as error:  # a camera must never take the others down
            log.error("%s: %s. Trying again in 10 seconds.", camera["name"], error)
            stop.wait(10)
            continue
        if args.fast:
            return
        # a simulated video file loops, so reaching here means we were stopped


def refresh_profiles(sink: BackendSink, runners: dict) -> int:
    """Gives the running cameras their seats' latest threshold profiles (POST-04). Returns the number of seats changed."""
    try:
        cameras = {c["id"]: c for c in sink.cameras()}
    except Exception as error:  # the backend may be briefly away; try again next time
        log.warning("Could not refresh threshold profiles: %s", error)
        return 0
    changed = 0
    for camera_id, runner in list(runners.items()):
        if camera_id in cameras:
            runner.camera = cameras[camera_id]
            changed += runner.apply_profiles(cameras[camera_id])
    if changed:
        log.info("Threshold profiles changed for %s seat(s)", changed)
    return changed


def start_camera(camera: dict, detector, sink, args, stop, runners) -> threading.Thread:
    thread = threading.Thread(target=run_camera, args=(camera, detector, sink, args, stop, runners), name=camera["name"], daemon=True)
    thread.start()
    return thread


def wanted(cameras: list[dict], only: str | None) -> list[dict]:
    return [c for c in cameras if not only or only.lower() in c["name"].lower()]


def main() -> None:
    parser = argparse.ArgumentParser(description="DEMPO AI service")
    parser.add_argument("--fast", action="store_true", help="demo: play video minutes as fast as the model allows")
    parser.add_argument("--minutes", type=float, default=10, help="with --fast: video minutes to play per camera")
    parser.add_argument("--camera", default=None, help="only cameras whose name contains this text")
    parser.add_argument("--model", default=settings.pose_model)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    sink = BackendSink(settings.backend_url, settings.service_token)
    log.info("Server: %s", sink.base_url)
    try:
        cameras = wanted(sink.cameras(), args.camera)
    except BackendError as error:
        log.error("%s", error)
        return
    from dempo_ai.pose import PoseEstimator  # loads torch, so import only when needed

    detector = LockedDetector(PoseEstimator(args.model))
    stop = threading.Event()
    runners: dict = {}
    started: dict[str, threading.Thread] = {}
    if not cameras:
        log.warning("The server has no active camera yet. Add one in DEMPO (Cameras > Add); it is picked up within a minute.")
    for camera in cameras:
        started[camera["id"]] = start_camera(camera, detector, sink, args, stop, runners)
    if cameras:
        log.info("Running %s camera(s): %s", len(cameras), ", ".join(c["name"] for c in cameras))
    next_refresh = time.monotonic() + settings.profile_refresh_seconds
    next_scan = time.monotonic() + DISCOVERY_SECONDS
    try:
        while not args.fast or any(t.is_alive() for t in started.values()):
            time.sleep(1)
            if not args.fast and time.monotonic() >= next_scan:
                next_scan = time.monotonic() + DISCOVERY_SECONDS
                discover(sink, args, detector, stop, runners, started)
            if time.monotonic() >= next_refresh:
                refresh_profiles(sink, runners)
                next_refresh = time.monotonic() + settings.profile_refresh_seconds
    except KeyboardInterrupt:
        log.info("Stopping...")
        stop.set()
        for thread in started.values():
            thread.join(timeout=15)


DISCOVERY_SECONDS = 20.0  # also how fast a picture asked for in DEMPO (to draw zones on) is sent


def discover(sink, args, detector, stop, runners, started) -> None:
    """Starts cameras that were added in DEMPO after this program started."""
    try:
        cameras = wanted(sink.cameras(), args.camera)
    except BackendError as error:
        log.warning("Could not look for new cameras: %s", error)
        return
    for camera in cameras:
        thread = started.get(camera["id"])
        if thread is None or not thread.is_alive():
            log.info("Starting camera: %s", camera["name"])
            started[camera["id"]] = start_camera(camera, detector, sink, args, stop, runners)
        if camera.get("snapshot_requested") and camera.get("stream_url"):
            threading.Thread(target=send_snapshot, args=(camera, sink), name="snapshot", daemon=True).start()


MAX_PICTURE_WIDTH = 1280
MAX_PICTURE_BYTES = 300_000  # the server accepts 450 000


def encode_for_upload(image) -> bytes | None:
    """A JPEG small enough to upload: wide pictures (4K cameras) are shrunk, quality is lowered until it fits."""
    height, width = image.shape[:2]
    if width > MAX_PICTURE_WIDTH:
        image = cv2.resize(image, (MAX_PICTURE_WIDTH, round(height * MAX_PICTURE_WIDTH / width)), interpolation=cv2.INTER_AREA)
    for quality in (75, 60, 45, 30):
        ok, data = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
        if ok and len(data) <= MAX_PICTURE_BYTES:
            return data.tobytes()
    return None


def send_snapshot(camera: dict, sink) -> None:
    """Grabs one good picture and uploads it so the zone editor has a background. Never stores or sends anything else."""
    try:
        frame = None
        for latest in VideoCamera(camera["stream_url"], frame_interval=0.5).frames(max_frames=3):
            frame = latest.image  # keep the last of a few frames: the first ones can be grey while the stream settles
        jpeg = encode_for_upload(frame) if frame is not None else None
        if jpeg is None:
            log.warning("%s: could not take the zone picture.", camera["name"])
            return
        code, message = sink.snapshot(camera["id"], jpeg)
        log.info("%s: zone picture %s.", camera["name"], "sent" if code == 200 else f"not sent ({message})")
    except CameraError as error:
        log.warning("%s: could not take the zone picture: %s", camera["name"], error)


if __name__ == "__main__":
    main()
