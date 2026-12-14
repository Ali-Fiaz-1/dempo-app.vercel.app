"""Phase 1 AI demo: run YOLOv8-Pose on a simulated camera and draw the skeleton.

Examples:
  python -m dempo_ai.demo                                   # sample clip, 20 analysed frames
  python -m dempo_ai.demo --source path/to/clip.mp4 --frames 60
  python -m dempo_ai.demo --source rtsp://user:pass@camera/stream --frames 30
  python -m dempo_ai.demo --send                            # also post events to the backend

Outputs (in ai/output/): an annotated video, a snapshot image and posture events (JSON lines).
No input frames are stored (POST-07); the outputs are for the demo only.
"""

import argparse
import time
from collections import Counter
from pathlib import Path

import cv2

from dempo_ai.camera import VideoCamera
from dempo_ai.config import settings
from dempo_ai.draw import draw_header, draw_person
from dempo_ai.events import BackendSink, JsonlSink, PostureEvent
from dempo_ai.posture import PostureThresholds, classify


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="DEMPO AI demo: YOLOv8-Pose on a simulated camera")
    parser.add_argument("--source", default=str(settings.samples_dir / "sample_office.mp4"), help="video file, RTSP URL or webcam number")
    parser.add_argument("--camera-id", default="sim-cam-01", help="camera id; for --send use the camera's UUID from the backend")
    parser.add_argument("--zone-id", default=None, help="seat zone id (UUID) of the person; the backend finds the employee from it")
    parser.add_argument("--frames", type=int, default=20, help="number of frames to analyse")
    parser.add_argument("--interval", type=float, default=settings.frame_interval_seconds, help="seconds between analysed frames")
    parser.add_argument("--model", default=settings.pose_model)
    parser.add_argument("--out", type=Path, default=settings.output_dir)
    parser.add_argument("--send", action="store_true", help="also post events to the backend")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    source: str | int = int(args.source) if args.source.isdigit() else args.source

    if isinstance(source, str) and source == str(settings.samples_dir / "sample_office.mp4") and not Path(source).exists():
        from dempo_ai.make_sample import make_sample

        print("No sample clip yet, creating a dummy one from the Ultralytics sample images...")
        make_sample()

    from dempo_ai.pose import PoseEstimator  # loads torch, so import only when needed

    estimator = PoseEstimator(args.model)
    thresholds = PostureThresholds(
        min_person_confidence=settings.min_person_confidence, min_keypoint_confidence=settings.min_keypoint_confidence
    )
    camera = VideoCamera(source, frame_interval=args.interval)

    args.out.mkdir(parents=True, exist_ok=True)
    events = JsonlSink(args.out / "posture_events.jsonl")
    backend = BackendSink(settings.backend_url, settings.service_token) if args.send else None
    writer = None
    totals: Counter[str] = Counter()
    people_seen = 0
    snapshot_has_people = False
    timings = []

    try:
        for frame in camera.frames(max_frames=args.frames):
            started = time.perf_counter()
            people = estimator.detect(frame.image)
            timings.append(time.perf_counter() - started)
            image = frame.image.copy()
            people_seen = max(people_seen, len(people))

            for number, person in enumerate(people, start=1):
                result = classify(person, thresholds)
                totals[result.posture.value] += 1
                draw_person(image, person, result, f"P{number}", thresholds.min_keypoint_confidence)
                event = PostureEvent(
                    camera_id=args.camera_id, zone_id=args.zone_id, person_index=number, posture=result.posture.value,
                    confidence=person.confidence, torso_lean_deg=result.torso_lean_deg,
                    neck_forward_ratio=result.neck_forward_ratio, reasons=result.reasons,
                    frame_index=frame.index, video_time_s=frame.timestamp,
                )
                events.send(event)
                if backend:
                    code, message = backend.send(event)
                    if code != 200:
                        print(f"Backend answered {code}: {message}. Not sending more events.")
                        backend.close()
                        backend = None
                    else:
                        print(f"  sent: {message}")

            draw_header(image, f"DEMPO AI | {args.camera_id} | frame {frame.index} | t={frame.timestamp:.0f}s | people: {len(people)}")
            if writer is None:
                h, w = image.shape[:2]
                writer = cv2.VideoWriter(str(args.out / "annotated.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 2, (w, h))
            writer.write(image)
            # Snapshot: the first frame with a person in it (or frame 0 if nobody is ever detected).
            if (frame.index == 0 or people) and not snapshot_has_people:
                cv2.imwrite(str(args.out / "snapshot.jpg"), image)
                snapshot_has_people = bool(people)
            print(f"frame {frame.index:3d}  t={frame.timestamp:5.1f}s  people={len(people)}  "
                  + "  ".join(f"P{i}={classify(p, thresholds).posture.value}" for i, p in enumerate(people, start=1)))
    finally:
        events.close()
        if writer is not None:
            writer.release()
        if backend:
            backend.close()

    average_ms = 1000 * sum(timings) / max(1, len(timings))
    print("\nSummary")
    print(f"  frames analysed : {len(timings)}")
    print(f"  most people     : {people_seen}")
    print(f"  posture results : {dict(totals)}")
    print(f"  average time    : {average_ms:.0f} ms per frame")
    print(f"  outputs         : {args.out / 'annotated.mp4'}, {args.out / 'snapshot.jpg'}, {events.path}")


if __name__ == "__main__":
    main()
