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

## Running as a service (Part 3.3)

```
python -m dempo_ai.run                       # real time, every active camera in the backend, until Ctrl+C
python -m dempo_ai.run --fast --minutes 10   # demo: play 10 video minutes per camera in a few seconds
python -m dempo_ai.run --camera Lahore       # only cameras whose name contains this
```

Settings (`ai/.env` or environment): `BACKEND_URL`, `SERVICE_TOKEN` (= `AI_SERVICE_TOKEN` of the backend), and optional
`WORKING_MOTION`, `IDLE_AFTER_MINUTES`, `INACTIVE_AFTER_MINUTES`, `ABSENT_PRESENT_RATIO`, `BAD_POSTURE_RATIO`, `HEARTBEAT_SECONDS`, `PROFILE_REFRESH_SECONDS`,
`MIN_PERSON_CONFIDENCE`, `POSE_IMAGE_SIZE` (1280: each picture is looked at twice, big for far people and at 640 for near people, about 0.8 s without a graphics card; 640 is one look, about 0.2 s, but misses far people).

- **Before the first real test run `python -m dempo_ai.check`** (see `docs/CAMERA-TEST-SHEET.md`). RTSP is read over TCP with 10 s timeouts; passwords are hidden in every message;
  a dropped camera or a down server is retried and never stops the program; unsent results are kept and resent; cameras added in DEMPO start within about 20 s; a still picture is
  sent only when the Super Admin asks for one (to draw zones).
- It asks the backend for the cameras (`GET /ai/cameras`: address, video file, zones). Simulated cameras play a file from `samples/`
  in a loop; IP cameras use their RTSP address. A failing camera is retried every 10 s and never stops the others.
- **Seat zones** (polygons as fractions of the frame): the person whose body centre is inside a seat zone is that seat's person.
  Each seat gets one `minute` result per minute (posture good/bad/uncertain with reasons, activity) and a quick `change` event
  when the state changes (debounced 3 frames). The backend finds the employee from the zone.
- **Rules (Annex B.2):** *Absent* if seen in under 50 % of the minute's frames. A minute is *moving* when the upper body
  moves at least 0.03 shoulder widths per frame. *Working* = moving; *Idle* after 3 still minutes in a row; *Inactive*
  after 15. Posture per frame: bad when the neck leans forward over 30°, the torso over 20°, or the shoulders tilt over
  10° (tilt only when the person faces the camera); a minute is *Bad* when at least 60 % of its confident frames are bad
  and *Uncertain* when under 50 % are confident.
- **Entry/Exit zones:** people are tracked frame to frame (no identity, no picture) and counted once as they cross the zone:
  toward the camera = in, away = out (`toward_camera_is_entry` flips this). Counts go out each minute (`/ai/zone-counts`).
- **Heartbeats** every 30 s with frames analysed; an error such as a missing video is reported in the heartbeat, so the camera
  shows Offline in the web app.
- Browser webcam mode needs no AI service.

## Accuracy measurement (Section 7.2)

```
python -m dempo_ai.measure                 # samples/labels.csv -> output/measurement.md
python -m dempo_ai.measure --sweep         # also tries other limits
```

The labels file lists each clip's stretches with the human label (good/bad, working/idle). See the top of
`dempo_ai/measure.py`. Results: `docs/AI-MEASUREMENT-ROUND-1.md`, `-2.md` and `-3.md`.
Round 3 (many people in one office picture): `python -m dempo_ai.measure_crowd`.

## Test clips

See [samples/README.md](samples/README.md) for the camera position and recording rules.

## Licence note

Ultralytics YOLOv8 is AGPL-3.0. That is fine for the academic project. Commercial use needs an Ultralytics
enterprise licence.
