"""Run the AI service against the backend: every active camera, per-minute results, heartbeats and door counts.

Examples:
  python -m dempo_ai.run                         # real time, all cameras, until stopped (Ctrl+C)
  python -m dempo_ai.run --fast --minutes 10     # demo: play 10 video minutes per camera in a few seconds
  python -m dempo_ai.run --camera "Lahore"       # only cameras whose name contains this text

Needs the backend address and the service token (SERVICE_TOKEN here = AI_SERVICE_TOKEN there) in ai/.env or the
environment. Simulated cameras read the video file named in the camera from ai/samples/. No frame is stored.
"""

import argparse
import logging
import threading
import time

from dempo_ai.config import settings
from dempo_ai.events import BackendSink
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


def main() -> None:
    parser = argparse.ArgumentParser(description="DEMPO AI service")
    parser.add_argument("--fast", action="store_true", help="demo: play video minutes as fast as the model allows")
    parser.add_argument("--minutes", type=float, default=10, help="with --fast: video minutes to play per camera")
    parser.add_argument("--camera", default=None, help="only cameras whose name contains this text")
    parser.add_argument("--model", default=settings.pose_model)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    sink = BackendSink(settings.backend_url, settings.service_token)
    cameras = [c for c in sink.cameras() if not args.camera or args.camera.lower() in c["name"].lower()]
    if not cameras:
        log.error("The backend has no cameras to run.")
        return
    from dempo_ai.pose import PoseEstimator  # loads torch, so import only when needed

    detector = LockedDetector(PoseEstimator(args.model))
    stop = threading.Event()
    runners: dict = {}
    threads = [
        threading.Thread(target=run_camera, args=(c, detector, sink, args, stop, runners), name=c["name"], daemon=True)
        for c in cameras
    ]
    for thread in threads:
        thread.start()
    log.info("Running %s camera(s): %s", len(cameras), ", ".join(c["name"] for c in cameras))
    next_refresh = time.monotonic() + settings.profile_refresh_seconds
    try:
        while any(t.is_alive() for t in threads):
            time.sleep(1)
            if time.monotonic() >= next_refresh:
                refresh_profiles(sink, runners)
                next_refresh = time.monotonic() + settings.profile_refresh_seconds
    except KeyboardInterrupt:
        log.info("Stopping...")
        stop.set()
        for thread in threads:
            thread.join(timeout=15)


if __name__ == "__main__":
    main()
