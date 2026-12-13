# DEMPO AI vision service

Owner: **B – M. Fareed**

Finds people in camera frames with **YOLOv8-Pose**, estimates 17 body keypoints, draws the skeleton and gives a
first posture label (Good / Bad / Uncertain). No input frames are stored.

## Phase 1 scope

| Item | File |
|---|---|
| YOLOv8n-Pose: people and 17 keypoints (AI-01, AI-02) | `dempo_ai/pose.py` |
| Simulated camera: video file looped as a live camera (CAM-04), frame interval (CAM-05) | `dempo_ai/camera.py` |
| Skeleton overlay | `dempo_ai/draw.py` |
| First-draft posture rules: torso lean and head-forward; low confidence → Uncertain (AI-05) | `dempo_ai/posture.py` |
| Posture events to a JSON-lines file or the backend | `dempo_ai/events.py` |
| Demo command | `dempo_ai/demo.py` |
| Dummy test clip made from the Ultralytics sample images | `dempo_ai/make_sample.py` |

Phase 2 adds per-minute posture and activity (Working / Idle / Inactive / Absent), seat zones, automatic attendance,
the browser webcam, live view and the backend endpoint for events.

## Run

```bash
cd ai
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m dempo_ai.demo
```

The first run downloads the `yolov8n-pose.pt` model (about 6.5 MB) and creates a dummy clip in `samples/`.
Results are written to `output/`:

- `annotated.mp4` – the video with skeletons and posture labels
- `snapshot.jpg` – one annotated frame
- `posture_events.jsonl` – one event per person per analysed frame

Other sources:

```bash
python -m dempo_ai.demo --source samples/my_clip.mp4 --frames 60
python -m dempo_ai.demo --source rtsp://user:password@192.168.1.20/stream1
python -m dempo_ai.demo --source 0          # first webcam
```

Tests (no model needed): `pytest`

## Test clips

See [samples/README.md](samples/README.md) for the camera position and recording rules.

## Licence note

Ultralytics YOLOv8 is AGPL-3.0. That is fine for the academic project. Commercial use needs an Ultralytics
enterprise licence.
