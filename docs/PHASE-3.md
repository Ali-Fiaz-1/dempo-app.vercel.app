# Phase 3 – Identity, cameras, AI and live monitoring (27 Dec – 5 Jan)

Part-by-part notes and the API the app screens use. Plan and dates: [ROADMAP.md](ROADMAP.md).

| Part | What | Status |
|---|---|---|
| 3.1 | Face backend | Done 15 Dec |
| 3.2 | Face screens | Done 15 Dec (camera step tested with a stand-in; see below) |
| 3.3 | AI service | Planned |
| 3.4 | Live monitoring | Planned |
| 3.5 | Measurement round 1, Phase 3 test, tag | Planned |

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
