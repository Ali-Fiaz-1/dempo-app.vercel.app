# ruff: noqa: E501  (the advice texts are long on purpose)
"""Self-check for a real camera set-up. Run this on the AI computer BEFORE the first real test:

  python -m dempo_ai.check                    # server, token, every camera DEMPO knows, the model, a picture from each camera
  python -m dempo_ai.check --url rtsp://user:pass@192.168.1.20:554/stream1     # only try one camera address (no server needed)
  python -m dempo_ai.check --snapshot         # also save a picture with the seat zones and detected people to ai/output/ (a local file)

Every step prints OK, WARN or PROBLEM and, for a problem, what to do. The exit code is 1 when a PROBLEM was found.
Nothing is stored or sent except one heartbeat per camera (it tells DEMPO that the camera works).
"""

import argparse
import re
import socket
import sys
import time
from urllib.parse import urlsplit

import cv2
import numpy as np

from dempo_ai.camera import CameraError, VideoCamera, redact
from dempo_ai.config import settings
from dempo_ai.events import BackendError, BackendSink, explain
from dempo_ai.zones import Zone, best_in_zone

OUTPUT: list[tuple[str, str, str]] = []  # (level, text, advice)


def report(level: str, text: str, advice: str = "") -> None:
    OUTPUT.append((level, text, advice))
    print(f"[{level:<7}] {text}")
    if advice:
        print(f"           -> {advice}")


# ---------------------------------------------------------------- pure checks (tested without a camera)


def url_problems(url: str) -> list[tuple[str, str, str]]:
    """Mistakes people make in a camera address. Returns (level, text, advice) tuples."""
    out: list[tuple[str, str, str]] = []
    low = url.strip().lower()
    if url != url.strip():
        out.append(("WARN", "The address has a space at the start or end.", "Remove the spaces."))
    if not low.startswith(("rtsp://", "rtsps://")):
        out.append(("PROBLEM", "The address does not start with rtsp://", "Take the RTSP address from the camera's manual or web page, for example rtsp://user:password@192.168.1.20:554/stream1"))
        return out
    parts = urlsplit(url.strip())
    authority = url.strip().split("://", 1)[1].split("/", 1)[0]
    if authority.count("@") > 1:
        out.append(("PROBLEM", "The password contains an @ sign, which breaks the address.", "Write @ as %40 in the password (and : as %3A, / as %2F), or choose a simpler camera password."))
    elif "@" not in authority:
        out.append(("WARN", "The address has no user name and password.", "Most cameras need them: rtsp://user:password@ip:554/path"))
    if not parts.hostname:
        out.append(("PROBLEM", "The address has no camera host.", "Use the camera's IP address, for example 192.168.1.20"))
    if " " in url.strip():
        out.append(("PROBLEM", "The address contains a space.", "Remove the space or write it as %20."))
    if not parts.path or parts.path == "/":
        out.append(("WARN", "The address has no stream path.", "Most cameras need one, for example /stream1 or /Streaming/Channels/102. See the camera's manual."))
    if parts.port is None:
        out.append(("INFO", "No port in the address, so the standard RTSP port 554 is used.", ""))
    if re.search(r"(?i)/(h264|streaming/channels/1\d{2}0?1|cam/realmonitor.*subtype=0)", url):
        out.append(("INFO", "This looks like the main (high quality) stream.", "A lower quality sub-stream is faster and enough for DEMPO (for example .../102 on Hikvision, subtype=1 on Dahua)."))
    return out


def picture_problems(image: np.ndarray) -> list[tuple[str, str, str]]:
    """Is the picture good enough to analyse? Dark, blurred, tiny or flat pictures give bad results."""
    out: list[tuple[str, str, str]] = []
    height, width = image.shape[:2]
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    brightness = float(gray.mean())
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    if min(height, width) < 360:
        out.append(("WARN", f"The picture is small ({width}x{height}).", "Use a stream of at least 640x360 so the person is large enough."))
    if brightness < 40:
        out.append(("WARN", f"The picture is very dark (brightness {brightness:.0f} of 255).", "Add light or move the camera; people are missed in the dark."))
    elif brightness > 220:
        out.append(("WARN", f"The picture is very bright (brightness {brightness:.0f} of 255).", "Avoid a window or lamp facing the camera."))
    if float(gray.std()) < 8:
        out.append(("PROBLEM", "The picture is almost one flat colour.", "The camera lens may be covered, the camera is switched off, or the stream shows a grey error screen."))
    if sharpness < 20:
        out.append(("WARN", f"The picture looks blurred (sharpness {sharpness:.0f}).", "Clean the lens and focus the camera."))
    return out


# ---------------------------------------------------------------- the steps


def check_server(sink: BackendSink) -> list[dict] | None:
    host = sink.host
    try:
        import httpx

        root = str(httpx.URL(sink.base_url).copy_with(path="/health"))
        response = httpx.get(root, timeout=20)
        health = response.json()
        if response.status_code == 200 and health.get("database") == "ok":
            report("OK", f"Server {host} is up (version {health.get('version')}), database ok.")
        else:
            report("PROBLEM", f"Server {host} answered but is not healthy: {response.text[:120]}", "Open the DEMPO app; check Settings > System status.")
    except Exception as error:  # noqa: BLE001
        report("PROBLEM", f"Cannot reach the server {host} ({type(error).__name__}).", explain(0, host, type(error).__name__))
        return None
    try:
        cameras = sink.cameras()
    except BackendError as error:
        report("PROBLEM", "The server did not accept the service token.", str(error))
        return None
    report("OK", f"Service token accepted. DEMPO has {len(cameras)} active camera(s).")
    if not cameras:
        report("PROBLEM", "No active camera in DEMPO.", "In the app: Cameras > Add (name, branch, RTSP address). Then run this check again.")
    return cameras


def check_model(name: str):
    t = time.time()
    try:
        from dempo_ai.pose import PoseEstimator

        detector = PoseEstimator(name)
        detector.detect(np.zeros((360, 640, 3), np.uint8))
    except Exception as error:  # noqa: BLE001
        report("PROBLEM", f"The AI model could not start ({type(error).__name__}: {str(error)[:100]}).", "The first run downloads a 6.5 MB model: this computer needs internet access to github.com. Or copy yolov8n-pose.pt into the ai folder.")
        return None
    report("OK", f"AI model ready ({time.time() - t:.1f} s to load).")
    return detector


def probe_port(url: str) -> bool:
    parts = urlsplit(url)
    host, port = parts.hostname, parts.port or 554
    try:
        with socket.create_connection((host, port), timeout=5):
            report("OK", f"The camera's network address {host}:{port} answers.")
            return True
    except OSError as error:
        report("PROBLEM", f"Nothing answers at {host}:{port} ({error.__class__.__name__}).", "Is the camera on and on the same network as this computer? Is the IP address right? Does the camera use another RTSP port (often 554, sometimes 8554 or 10554)?")
        return False


def check_camera(name: str, url: str, zones: list[dict], detector, sink: BackendSink | None, camera_id: str | None, snapshot: bool) -> None:
    print(f"\n--- Camera: {name}  ({redact(url)})")
    for level, text, advice in url_problems(url):
        report(level, text, advice)
    if any(level == "PROBLEM" for level, _, _ in OUTPUT[-5:]) and not url.lower().startswith(("rtsp://", "rtsps://")):
        return
    if url.lower().startswith(("rtsp://", "rtsps://")) and not probe_port(url):
        return
    started = time.time()
    frames = []
    try:
        for frame in VideoCamera(url, frame_interval=0.5).frames(max_frames=4):
            frames.append(frame)
    except CameraError as error:
        message = str(error)
        advice = "Check the user name and password (log in to the camera's own web page with them), the stream path, and that RTSP is switched on in the camera."
        if "No new picture" in message or "stopped sending" in message:
            advice = "The camera connected but stopped sending. Try the sub-stream (lower quality), a wired network, or restart the camera."
        report("PROBLEM", f"The camera did not give a picture: {message[:160]}", advice)
        return
    if not frames:
        report("PROBLEM", "The camera connected but gave no picture.", "Try another stream path or the sub-stream.")
        return
    first = frames[-1].image
    height, width = first.shape[:2]
    seconds = max(0.1, frames[-1].timestamp - frames[0].timestamp)
    report("OK", f"Got {len(frames)} pictures, {width}x{height}, in {time.time() - started:.1f} s.")
    for level, text, advice in picture_problems(first):
        report(level, text, advice)
    people = []
    if detector is not None:
        people = detector.detect(first)
        report("OK" if people else "WARN", f"The AI sees {len(people)} person/people in the picture.",
               "" if people else "If somebody sits in view and is not seen: the camera may be too high or too far, or the light too weak. Ask the person to face or stand side-on to the camera.")
    seats = [Zone.from_api(z) for z in zones if z["zone_type"] == "work_seat"]
    if not zones:
        report("WARN", "This camera has no zones yet.", "In the app: Cameras > open this camera > draw a seat zone over each desk and choose the employee.")
    for zone in seats:
        if not zone.has_employee:
            report("WARN", f"Seat zone '{zone.name}' has no employee.", "Assign the employee in the zone settings, otherwise nothing is recorded for it.")
        elif detector is not None:
            person = best_in_zone(people, zone, width, height)
            report("OK" if person else "INFO", f"Seat '{zone.name}': " + ("a person is inside the zone." if person else "nobody in the zone right now."),
                   "" if person else "Fine if the seat is empty. If somebody sits there, the zone does not cover them: redraw it larger around the desk and upper body.")
    if sink is not None and camera_id:
        code, message = sink.heartbeat(camera_id, len(frames), seconds)
        if code == 200:
            report("OK", f"Told DEMPO that the camera works (status now: {message}).")
        else:
            report("PROBLEM", "DEMPO did not accept the camera heartbeat.", message)
    if snapshot:
        save_snapshot(name, first, people, [Zone.from_api(z) for z in zones])


def save_snapshot(name: str, image: np.ndarray, people, zones: list[Zone]) -> None:

    from dempo_ai.keypoints import INDEX, SKELETON

    canvas = image.copy()
    h, w = canvas.shape[:2]
    for z in zones:
        pts = np.array([[int(x * w), int(y * h)] for x, y in z.polygon], np.int32)
        cv2.polylines(canvas, [pts], True, (0, 200, 255), 2)
        cv2.putText(canvas, z.name, tuple(pts[0]), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 255), 2)
    for p in people:
        x1, y1, x2, y2 = (int(v) for v in p.box)
        cv2.rectangle(canvas, (x1, y1), (x2, y2), (80, 220, 80), 2)
        for a, b in SKELETON:
            pa, pb = p.keypoints[INDEX[a]], p.keypoints[INDEX[b]]
            if pa.confidence > 0.5 and pb.confidence > 0.5:
                cv2.line(canvas, (int(pa.x), int(pa.y)), (int(pb.x), int(pb.y)), (255, 255, 255), 2)
    settings.output_dir.mkdir(parents=True, exist_ok=True)
    path = settings.output_dir / ("check-" + re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-") + ".jpg")
    cv2.imwrite(str(path), canvas)
    report("INFO", f"Saved a picture with the zones and detected people: {path}", "Look at it, then delete it. It is a local file only.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DEMPO camera set-up check")
    parser.add_argument("--url", help="only test this camera address (no server needed)")
    parser.add_argument("--snapshot", action="store_true", help="save a checking picture with zones and people to ai/output/")
    parser.add_argument("--no-model", action="store_true", help="skip the AI model (faster; no person detection)")
    parser.add_argument("--model", default=settings.pose_model)
    args = parser.parse_args(argv)
    print("DEMPO camera check\n")

    detector = None if args.no_model else check_model(args.model)
    if args.url:
        check_camera("(address given)", args.url, [], detector, None, None, args.snapshot)
    else:
        if not settings.service_token:
            report("PROBLEM", "SERVICE_TOKEN is empty.", "Put SERVICE_TOKEN=<the same value as AI_SERVICE_TOKEN on the server> in the file ai/.env")
        sink = BackendSink(settings.backend_url, settings.service_token)
        print(f"Server address used: {sink.base_url}")
        cameras = check_server(sink)
        for camera in cameras or []:
            if camera["source_type"] != "rtsp":
                report("INFO", f"Camera '{camera['name']}' is a simulated camera (a video file); nothing to check.")
                continue
            check_camera(camera["name"], camera["stream_url"], camera["zones"], detector, sink, camera["id"], args.snapshot)
    problems = [t for level, t, _ in OUTPUT if level == "PROBLEM"]
    warns = [t for level, t, _ in OUTPUT if level == "WARN"]
    print("\n=== Result: " + ("ALL GOOD" if not problems and not warns else f"{len(problems)} problem(s), {len(warns)} warning(s)") + " ===")
    if problems:
        print("Fix the PROBLEM lines first (top to bottom), then run the check again.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
