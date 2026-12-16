# Phase 3 – Identity, cameras, AI and live monitoring (27 Dec – 5 Jan)

Part-by-part notes and the API the app screens use. Plan and dates: [ROADMAP.md](ROADMAP.md).

| Part | What | Status |
|---|---|---|
| 3.1 | Face backend | Done 15 Dec |
| 3.2 | Face screens | Done 15 Dec (camera step tested with a stand-in; see below) |
| 3.3 | AI service | Done 15 Dec |
| 3.4 | Live monitoring | Done 15 Dec; tested on two real laptops 16 Dec |
| 3.5 | Annex B rules, measurement round 1, threshold profiles, Phase 3 test | Done 16 Dec |

## Part 3.1 – Face backend

**Privacy:** the browser turns the face into a *face code* (128 numbers, face-api.js style) on the device and sends only
those numbers. No photo or video is stored. The code is stored **encrypted** (Fernet). The monitoring notice now says so.

**Liveness:** the server gives a one-time challenge (`blink`, `turn_left`, `turn_right`, `smile`, `nod`) that expires in
60 seconds. The browser sends 3 – 10 frames taken while the person does it. The server rejects frames that are too few,
that do not show one steady face, or that are identical copies (a still picture). This stops casual tricks; the
challenge itself is judged in the browser, so a stronger server-side check comes with the AI service (Part 3.3 / 4.4).

**Matching:** straight-line distance between two codes; below `FACE_MATCH_THRESHOLD` (default **0.5**, lower = stricter)
is the same person. One face can belong to one account only: a second enrolment of the same face is refused, and HR is told.

### Branch rule

`PATCH /branches/{id}` accepts `face_mode`:

| Value | Meaning |
|---|---|
| `button` (default) | Check in and out with the button, as before |
| `face_or_button` | Face is optional; a verified face labels the entry `face` |
| `face` | Check-in and check-out need a verified face (`403` without it) |

### Endpoints (`/api/v1/face`)

| Endpoint | Who | What |
|---|---|---|
| `GET /face/me` | any employee | `{enrolled, enrolled_at, face_mode}` |
| `POST /face/challenge` | any employee | `{challenge_id, action, expires_in}` |
| `POST /face/enrol` | any employee | body `{challenge_id, frames: [[128 numbers] × 3–10]}`; `409` if the face belongs to someone else |
| `POST /face/verify` | any employee | same body → `{matched, face_token, message}`; the `face_token` lasts 2 minutes. A mismatch is audited and alerts the branch manager, HR and the Super Admin |
| `GET /face/enrolment` | `employees.view` | who has enrolled, within the user's scope |
| `DELETE /face/{employee_id}` | `employees.manage` | HR face reset; the person can enrol again |
| `POST /face/kiosk/challenge`, `POST /face/kiosk/punch` | `attendance.manage` | kiosk: recognise whoever is at the camera (1 : N, within the kiosk user's branches) and check them in, or out if already in |

Check-in and check-out take the proof: `POST /attendance/check-in` body `{"face_token": "…"}` and
`POST /attendance/check-out` body `{"face_token": "…"}`. `GET /attendance/today` now also returns `face_mode` and `face_enrolled`.
Entries made with a face show `check_in_source: "face"`.

Audit actions: `face_enrolled`, `face_reset`, `face_mismatch`, `face_duplicate`, `face_not_recognised`, `face_check_in`, `face_check_out`.
Migration `0008` adds `face_profiles`, `face_challenges` and `branches.face_mode`.

## Part 3.2 – Face screens

- **Face library:** [face-api.js](https://github.com/vladmandic/face-api) (MIT) is bundled in `app/web/face/` with three small models
  (about 7 MB). It loads only when a face screen opens, so the rest of the app stays light. `app/web/face/dempo_face.js` is our helper:
  camera, face finding, the liveness action (blink, turn, smile, nod, judged from the 68 face landmarks) and the face code.
- **Screens:**
  - *My profile → Face check-in:* enrol or enrol again.
  - *Attendance → My day:* at `face` and `face_or_button` branches the card shows **Check in with face / Check out with face**
    (the camera opens, the person does the action, the proof goes with the check-in). `face` hides the plain buttons.
    If the person has not enrolled yet, the enrolment opens first.
  - *Time → Kiosk* (`attendance.manage`): a tablet or PC at the door. It waits for a face, asks for a short action and
    checks the person in, or out if already in. Sign in on the kiosk with a manager or HR account.
  - *People → Face enrolment* (`employees.view`): who has enrolled, filter, and **Reset face** (`employees.manage`).
  - *Branches → edit:* **Check-in method** (button only / face or button / face only).
- **Needs https** (or localhost) and the camera permission; a blocked or missing camera shows a clear message.
- **Tested:** the library on real video frames (models load in about 0.5 s, 128-number codes), the whole app-to-server flow
  (enrol, face check-in at a face-only branch, kiosk recognition, HR list) with the camera step stood in by codes from a sample
  video, and the no-camera message. **Not yet tested:** the live webcam liveness actions on a real person. Do this on a phone and a
  laptop with the real staging site before relying on it; the thresholds in `dempo_face.js` (`done()` and `metrics()`) are the knobs.


## Part 3.3: AI service and browser webcam mode

- **AI service** (`ai/`, see `ai/README.md`): `python -m dempo_ai.run` runs every active camera: seat-zone results per minute
  (posture, Working/Idle/Inactive/Absent), quick change events, heartbeats and entry/exit counts. New modules: `activity.py`,
  `zones.py`, `tracker.py`, `minute.py`, `runner.py`, `run.py`. 36 tests, no model needed.
- **Backend:**
  - `GET /ai/cameras` (service token): active cameras with the real stream address, video file, interval and zones.
  - `POST /monitoring/webcam-events` (`monitoring.self`): the signed-in employee's own results from the browser
    (same fields as `/ai/posture-events`, no zone). Needs the monitoring notice. Stored for the employee on a system-made
    *Browser webcams* camera (`source_type = webcam`, one per branch, never offline, not sent to the AI service, cannot be created by hand).
    Feeds the same automatic attendance and activity logic as a seat zone.
- **Browser webcam mode** (*Monitoring → Webcam mode*, all staff): the camera is read on the device by face-api.js
  (`face/dempo_webcam.js`), the picture is shown on screen and never sent. A laptop sees a face, not a body, so posture means
  *too close to the screen* (face wider than 45 % of the frame) or *head tilted* (over 15°); activity comes from head movement.
  One result per minute is posted (`WebcamMonitor`, unit tested). The thresholds are starting values.
- **Tested:** AI end to end on the sample clip with a local backend (seat result Working/good, camera Online, fps 1.0); a bug
  found there (posture limits passed in the wrong order) is fixed and covered. **Not tested:** the webcam screen with a real camera
  (the test browser has none), IP cameras, and door counting on a real door clip.

## Part 3.4: Live monitoring

- **Live board** (*Overview → Live board*, `monitoring.view`: Super Admin, Branch Manager): every employee's state now
  (Working, Idle, Inactive, Checked in, Absent, Not started, On leave, Checked out, Day off), for how long, bad posture,
  check-in/out and breaks. Filter by state, branch and name. Refreshes itself every 10 s (`GET /live/status`). The door
  count per branch (`GET /headcount`) shows when Entry/Exit zones have counted people today. HR keeps no monitoring rights,
  as before (the board needs `monitoring.view`).
- **Cameras** (*Monitoring → Cameras*, `cameras.view` / `cameras.manage`): health (Online, Degraded, Offline, last frames,
  fps), add and edit (IP camera or simulated), connection test, switch off, delete. The system-made *Browser webcams* camera is
  shown but cannot be edited.
  - **Zones:** draw a zone by clicking its corners on the picture (or on a grid), drag corners to change the shape, set the type
    (seat, entry/exit, restricted) and the seat's employee. *Show camera picture* opens the live view (logged) behind the zones.
  - **Live view** of an office camera: `POST /cameras/{id}/live-view` (logged, CAMR-07). Simulated cameras play their video
    when `SIMULATED_VIDEO_BASE_URL` is set; IP cameras need the video relay (Part 4.4).
- **Live screen and webcam viewing (WebRTC):** on the Live board, the eye button on a row → *View screen* or *View webcam*.
  1. The viewer asks (`POST /view-sessions {employee_id, kind}`). The employee gets a notification and an orange bar on every
     page: *Accept* or *Decline*. A request expires after 60 s. One open request per employee.
  2. *Accept* first opens the browser's own prompt (choose a screen or window, or allow the camera). If the person says no
     there, the server is not told yes and nothing is shared.
  3. The picture goes straight from browser to browser. The server only passes the set-up messages
     (`POST /view-sessions/{id}/signal`, read with `GET /view-sessions/{id}?after=n`); nothing is recorded.
  4. While it is live the employee sees a red bar on every page, *"You are being viewed: … can see your screen now"*, with
     *Stop*. Either side can stop (`POST /view-sessions/{id}/end`); stopping in the browser's own sharing bar also ends it.
     A view with no sign of life from either side for 45 s is closed.
  - Audit: `view_requested`, `view_accepted`, `view_declined`, `view_ended`. `GET /view-sessions/mine`: who asked to view me.
  - Settings: `STUN_URLS` (default Google's public STUN), `TURN_URLS`, `TURN_USERNAME`, `TURN_CREDENTIAL` (TURN server comes
    with Part 4.4; without it some strict office or mobile networks cannot connect), `VIEW_REQUEST_SECONDS` (60),
    `VIEW_LOST_SECONDS` (45). Migration `0009` adds `view_sessions`.
  - Screen sharing works in Chrome, Edge and Firefox on a computer. Phones can share the webcam, not the screen.
- **Tested:** 12 backend tests (permissions, scope, accept, signals in order, decline, expiry, lost connection, audit,
  history, audit times in UTC) and 11 app unit tests (zone geometry, signal order, the employee's controller: nothing shared before Accept, a refused
  browser prompt does not accept, Stop, the browser's own Stop, the viewer stopping). In the browser: the screens and the whole
  request → accept → live video → stop flow between two signed-in tabs, with a made-up video standing in for the screen and
  camera (the test browser has neither); the zone editor (draw, assign, drag a corner, save, camera picture behind);
  camera live view of a simulated camera; the audit log screen (its times were shown in UTC; fixed). **Not tested:** a real screen and a real camera on two different computers and networks.
- **First real test (16 Dec):** phone ↔ laptop and laptop ↔ laptop all reached "Accepted", then failed to connect. Both
  sides sent their offer/answer and candidates correctly, but with STUN only there is no route between the two
  networks (and one test was on the same network whose router does not allow it). Fix: a TURN relay. The server now gets
  short-lived credentials from **Cloudflare TURN** (`CLOUDFLARE_TURN_KEY_ID`, `CLOUDFLARE_TURN_KEY_TOKEN`; the token never
  reaches a browser; credentials only while a view is live; reused for an hour; falls back to STUN if Cloudflare fails).
  Also: a phone asked for its screen now answers "cannot share its screen" at once (decline reason `not_supported`,
  `permission_denied` for a refused browser prompt), and a failed connection says whether a relay is missing.
- **Second real test (16 Dec):** after the relay, the viewer still stayed on "Connecting". Every set-up message was refused
  with a server error: the signal lock (`FOR UPDATE`) took in the joined viewer and employee rows, which Postgres does
  not allow (the SQLite tests ignore locks). The lock now takes only the view row; a test checks the SQL for Postgres.
  The owner then tested screen and webcam between two laptops: both work.

## Part 3.5: Annex B rules, measurement round 1, threshold profiles, Phase 3 test

- **AI rules now follow Annex B.2** exactly (they had drifted in 3.3), in the AI service and in browser webcam mode:
  present in ≥ 50 % of frames; *Working* = moving above the movement limit, *Idle* after 3 still minutes in a row,
  *Inactive* after 15; a minute is *Bad* when ≥ 60 % of its confident frames are bad, *Uncertain* when under 50 % are
  confident; per frame: forward neck inclination 30° (an angle now, measured from one side when an ear is hidden),
  torso lean 20°, shoulder tilt 10° (judged only when the person faces the camera).
- **Measurement tool** `python -m dempo_ai.measure` (Section 7.2): a labels file in, an agreement report out (person found,
  posture, activity, against the 95 % and 80 % targets), with a sweep of other limits. Round 1 on the five stock clips:
  detection 98 %, posture 3 of 3, activity 4 of 5, all targets met with the Annex B values unchanged. Report and notes:
  [AI-MEASUREMENT-ROUND-1.md](AI-MEASUREMENT-ROUND-1.md). Round 2 uses the Client's 20 clips (due 20 Dec) with
  `--labels samples/office.csv --round 2`.
- **AI threshold profiles (POST-04)**, *Settings → AI profiles* (Super Admin): Desk (the Annex B values, default),
  Call centre and Standing / Field as starting profiles; edit the limits, add, delete, make default; assign to departments
  and positions. For an employee the position's profile wins, then the department's, then the default.
  `GET /threshold-profiles`, `GET /threshold-profiles/options`, `POST`, `PATCH /{id}` (`department_ids` replaces the list),
  `DELETE /{id}` (not the default); audit `threshold_profile_created/updated/deleted` (the update lists old and new limits).
  `GET /ai/cameras` sends each seat's profile; the AI service applies it per seat and re-reads it every 5 minutes
  (`PROFILE_REFRESH_SECONDS`) without losing a seat's still-minute count. Migration `0010`. Browser webcam mode keeps its
  own face-based limits (a laptop camera sees no shoulders or hips).
- **Phase 3 test on staging (16 Dec):** 35 of 35 checks pass: face status, enrolment list and permissions, liveness
  challenge, enrol, a still photo refused, verify, HR reset; branch face rule; AI camera list closed to user tokens; webcam
  results only with `monitoring.self`; live board (manager yes, HR no, employee only their own row); headcount; cameras,
  zones, camera live view; view request, decline, accept with relay servers, set-up messages both ways, stop, "who viewed
  me", employees cannot ask; audit; threshold profiles (starting values, permissions, options, edit). The AI profiles
  screen was checked in the browser (edit, assign two departments: 4 people move from Desk to Call centre).
  **Still to do on real devices:** face enrolment and face check-in with a real person (liveness actions).

