# Phase 2 – Workforce core, cameras & AI (Wed 16 – Thu 31 Dec 2026)

**Status:** in progress (backend for Parts 2.1 to 2.4 is live on staging; app and AI work starts 16 Dec 2026) · **Completed:** – (filled in when the `phase-2-complete` tag is created)

Phase 1 (completed 13 Dec 2026) delivered the foundation: login and roles, branches, employees, the installable PWA,
the AI skeleton demo and live staging. Phase 2 adds everything an HR system needs, plus cameras and AI working live.

Requirement IDs (AUTH-01, ATND-03 …) are from the *Requirements & Delivery Plan*.

## The four parts

| Part | Dates | Theme | Demo at the end of the part |
|---|---|---|---|
| **2.1** | Wed 16 – Sat 19 Dec | People, shifts and camera set-up | Admin creates an employee, sets a shift and registers a camera with a seat zone |
| **2.2** | Sun 20 – Wed 23 Dec | Attendance, leave and the AI event pipeline | An employee checks in online; leave is requested and approved; the AI sends an event the backend stores |
| **2.3** | Thu 24 – Sun 27 Dec | Tasks, notifications, dashboards and per-minute AI | Manager assigns a task, employee completes it; notification and dashboards update; AI gives posture and activity per minute |
| **2.4** | Mon 28 – Thu 31 Dec | Live AI, integration and release | Seat-zone camera marks attendance automatically and the live status board changes; `phase-2-complete` tag |

Weekly pushes to GitHub: **Sun 20 Dec** and **Sun 27 Dec** (end of 2.1/2.2 and 2.3), plus the tag on **Thu 31 Dec**.

## Part 2.1 – People, shifts and camera set-up (16 – 19 Dec)

| Owner | Tasks |
|---|---|
| **C – Umair** (`backend/`) | Account creation with set-password email and password reset link (AUTH-01, AUTH-05; emails print to the log until an email account is provided) · deactivate and reactivate users (AUTH-08) · profile and password change API (AUTH-06) · editable role permissions (AUTH-10) · monitoring-notice acceptance (AUTH-11) · shifts and holidays API (ATND-01, ATND-08) · camera, zone and seat-assignment API (CAMR-01, 02, 05, 08) |
| **A – Hamza** (`app/`) | Users and roles screen (AUTH-10) · profile and change-password screens (AUTH-06) · set-password and reset-password screens (AUTH-05) · monitoring-notice screen on first login (AUTH-11) · employee add/edit form and profile tabs (EMPL-02, EMPL-03) · departments screen (EMPL-04) |
| **B – Fareed** (`ai/`, `app/lib/features/cameras/`) | Seat-zone logic: which zone and so which employee a detected person belongs to (CAMR-02, 08) · camera health checker: Online, Degraded, Offline (CAMR-03) · cameras and zones screen: register a camera and draw zones on a snapshot (CAMR-01, 02), using Umair's camera API |

**Done when:** Admin creates an employee and gets a set-password email in the log, assigns a shift, registers a camera and draws a seat zone.

### Part 2.1 backend is ready: API for the app

The staging API is live at `https://dempo-api-staging.vercel.app` (try every endpoint at `/docs`). What Hamza and Fareed can build on:

| Screen | Endpoints |
|---|---|
| Set / reset password | Emails link to the web app at `/#/set-password?token=...` (new account, valid 48 h) and `/#/reset-password?token=...` (30 min). The screen sends `POST /auth/reset-password {token, new_password}`. Forgot password: `POST /auth/forgot-password {email}` |
| Profile | `PATCH /auth/me {full_name, phone, avatar_url}` · `POST /auth/change-password {current_password, new_password}` (returns new tokens: store them) |
| Monitoring notice | `GET /auth/monitoring-notice` · `POST /auth/accept-monitoring-notice`; show the notice while `monitoring_accepted_at` is empty |
| Users and roles | `GET/POST /users`, `PATCH /users/{id}`, `POST /users/{id}/deactivate`, `/activate`, `/resend-setup` · `GET /roles`, `GET /roles/permissions` (checkbox groups), `POST/PATCH/DELETE /roles` |
| Employee form | `shift_id` on `POST/PATCH /employees` · `GET /shifts?branch_id=` |
| Shifts and holidays | `GET/POST/PATCH/DELETE /shifts` · `GET/POST/DELETE /holidays?year=` |
| Cameras and zones | `GET/POST/PATCH/DELETE /cameras`, `POST /cameras/{id}/test`, `GET/POST /cameras/{id}/zones`, `PATCH/DELETE /cameras/zones/{id}` (zone corners are fractions 0 to 1 of the frame; `employee_id` on a `work_seat` zone assigns the seat) |

Notes: emails are only written to the server log until the client provides an email account (SMTP). On the live demo, accounts created in the app therefore get no real email; the link can be re-sent with `/resend-setup` once email is set up.

## Part 2.2 – Attendance, leave and the AI event pipeline (20 – 23 Dec)

| Owner | Tasks |
|---|---|
| **C – Umair** | Manual check-in / check-out with manager correction (ATND-03) · late and early minutes against the shift (ATND-04) · end-of-day Absent job (ATND-10) · leave requests, approval and yearly quotas (ATND-09) · daily summary and monthly calendar data (ATND-07) · employee documents upload (EMPL-05) · **endpoint that receives posture events from the AI (POST-06), finished by Mon 21 Dec so Fareed can connect** |
| **A – Hamza** | **Check-in / check-out buttons with a webcam presence check** (a person must be in front of the camera) · attendance calendar and daily summary (ATND-07) · shifts, holidays and leave screens (ATND-01, 08, 09) · employee Documents tab (EMPL-05) |
| **B – Fareed** | Simulated camera service: an uploaded video plays in a loop like a live camera (CAMR-04) · AI sends posture events to Umair's endpoint (POST-06) · frame interval 1–10 s per camera (CAMR-05) · confidence rule: uncertain results are marked and not counted (POST-05) |

**Done when:** an employee checks in online and the calendar shows it; a leave request is approved and shows as "Leave"; the AI's event appears in the database.

### Part 2.2 backend is ready: API for the app and the AI

Live on the staging API (`https://dempo-api-staging.vercel.app/docs`), all paths under `/api/v1`. What Hamza and Fareed can build on:

| Screen / service | Endpoints |
|---|---|
| Check-in / check-out (home) | `GET /attendance/today` → `day_type` (working, holiday, off, leave), `shift`, `record`, `can_check_in`, `can_check_out`. Buttons: `POST /attendance/check-in {presence_confirmed}` (send `true` when the webcam saw a person) · `POST /attendance/check-out` |
| Attendance list (manager / HR) | `GET /attendance?from=&to=&branch_id=&employee_id=&status=present\|late\|absent&page=&page_size=` · add a missing day `POST /attendance {employee_id, work_date, check_in_at, check_out_at, reason}` · correct `PATCH /attendance/{id} {check_in_at, check_out_at, reason}` (reason required) |
| Daily summary | `GET /attendance/daily?date=&branch_id=` → `totals` per status and one row per employee |
| Monthly calendar | `GET /attendance/calendar?month=YYYY-MM&employee_id=` (without `employee_id`: my own). Day status: present, late, absent, leave, holiday, off, not_marked, upcoming |
| Leave | `GET /leave/balance?year=&employee_id=` · `POST /leave/requests {leave_type: annual\|sick\|casual, start_date, end_date, reason}` · `GET /leave/requests` · `POST /leave/requests/{id}/approve {comment}` · `/reject {comment}` (comment required) · `/cancel` · HR: `GET/PUT /leave/policy` |
| Documents tab | `GET /employees/{id}/documents` · upload `POST /employees/{id}/documents` (multipart: `file`, optional `title`) · `GET …/documents/{doc}/download` · `DELETE …/documents/{doc}` |
| AI service (Fareed) | `POST /ai/posture-events` with header `Authorization: Bearer <SERVICE_TOKEN>` and body `{events: [{camera_id, zone_id, posture: good\|bad\|uncertain, activity, confidence, captured_at, …}]}` (1–500 events). The seat zone tells the backend which employee it is; events of employees who have not accepted the monitoring notice are dropped. Try it: `python -m dempo_ai.demo --camera-id <uuid> --zone-id <uuid> --send` (token in the git-ignored `ai/.env`, ask Ali) · viewer `GET /posture-events` |
| End of day | Runs automatically every night at 00:05 Pakistan time (Vercel Cron): marks Absent (never on holidays, off days or approved leave) and closes open check-ins at shift end. Super Admin can run it by hand: `POST /attendance/close-day?date=` |

Rules: *late* = check-in after shift start + grace (default **10 min**), and `late_minutes` are counted **from shift start**; early exit = minutes before shift end; times are shown in Pakistan time (`check_in_local`). Approving leave removes Absent marks for those days. On staging a request body is limited to about **4.5 MB** (Vercel), so upload documents smaller than that there, although the real limit is 10 MB.

## Part 2.3 – Tasks, notifications, dashboards and per-minute AI (24 – 27 Dec)

| Owner | Tasks |
|---|---|
| **C – Umair** | Tasks API: create, assign, board moves, comments, attachments, overdue reminder 24 h before (TASK-01 to 05) · announcements API (ANNC-01) · notifications and reminders: All, Unread, Alerts, Reminders (ALRT-09) · attendance reminders at shift start plus grace · live status API for the dashboards |
| **A – Hamza** | Task board (To Do, In Progress, Review, Done) and task detail (TASK-01 to 04) · announcements screens (ANNC-01) · notification centre with tabs and unread counter (ALRT-09) · employee dashboard and HR dashboard (DASH-02, DASH-03) |
| **B – Fareed** | Posture quality per minute: Good, Bad, Uncertain, and activity state: Working, Idle, Inactive, Absent (POST-03) · threshold profiles: Desk, Call centre, Standing (POST-04) · person → seat zone → employee mapping · no event stored for an employee who has not accepted the monitoring notice (AUTH-11) · no video or image stored (POST-07) |

**Done when:** a manager assigns a task and the employee moves it to Review, the manager approves it, the notification centre shows reminders, and the AI output has one posture and one activity result per minute per person.

### Part 2.3 backend is ready: API for the app

Live on the staging API (`/docs`), all paths under `/api/v1`. What Hamza can build on:

| Screen | Endpoints |
|---|---|
| Task board | `GET /tasks?status=&assignee_id=&branch_id=&priority=&overdue=true&mine=true&search=&page_size=200` → group by `status` (todo, in_progress, review, done). Each task has `allowed_moves` (the columns this user may drop it on), `is_overdue` (highlight it, TASK-04) and `can_edit` |
| Task moves | `POST /tasks/{id}/move {to, comment}`. Employee: To Do → In Progress, In Progress → Review ("Mark as Completed"). Manager: Review → Done (approve) or Review → In Progress (return; the comment is saved on the task). Every other move is refused; nobody approves their own task |
| Create / edit task (Super Admin, Branch Manager) | `POST /tasks {title, description, assignee_id, due_at, priority: low\|medium\|high}` (`due_at` like `2026-12-20T18:00`, Pakistan time) · `PATCH /tasks/{id}` · `DELETE /tasks/{id}` |
| Task detail | `GET /tasks/{id}` (with `comments`: author and time) · `POST /tasks/{id}/comments {body}` · attachments: `POST /tasks/{id}/attachments` (multipart `file`, PDF/JPG/PNG, max 5 × 10 MB), `GET …/attachments/{aid}/download`, `DELETE …/attachments/{aid}` |
| Task numbers (TASK-05) | `GET /tasks/stats?employee_id=&branch_id=&due_from=&due_to=` → `completed_pct` (Done of all) and `on_time_pct` (sent to Review by the due time, of Done) |
| Announcements | Read: `GET /announcements` (only those for me, not expired). Manage (Super Admin, HR, Branch Manager for own branch): `GET /announcements/manage`, `POST /announcements {title, body, audience: all\|branch\|role, branch_id, role_id, expires_at}`, `PATCH /announcements/{id}`, `POST /announcements/{id}/withdraw` |
| Notification centre | `GET /notifications?tab=all\|unread\|alerts\|reminders` · bell counter `GET /notifications/unread-count` (poll every 10 s) · `POST /notifications/{id}/read` · `POST /notifications/read-all?tab=`. Each item has `category` (alert, reminder, info), `kind`, `title`, `body` and `link` (where to go in the app) |
| Employee dashboard (DASH-02) | `GET /dashboard/me` → today, this month's attendance totals, task numbers, next 5 tasks, leave balances, latest 5 announcements, unread count (`efficiency_score` comes in Phase 3) |
| HR dashboard (DASH-03) | `GET /dashboard/hr?branch_id=` → headcount, today's attendance totals, pending leave requests, late arrivals |
| Live status board (DASH-04, for Fareed's screen in 2.4) | `GET /live/status?branch_id=&department_id=&state=` (poll every 10 s) → one row per employee with `state`: working, idle, inactive, absent (from the AI, while its last result is under 3 minutes old), otherwise from attendance: present, checked_out, not_started, absent, on_leave, off |

How reminders work on staging: Vercel runs no scheduler during the day, so reminders (check-in reminder at shift start + grace, task due in 24 hours) are created the moment the app next asks for that user's notifications, which it does every 10 seconds while open. Each reminder is created once. You get notifications automatically for: new or changed task, task ready for review, approved or returned, new comment, leave approved or rejected, and announcements. Alerts (the Alerts tab) arrive in Phase 3.

## Part 2.4 – Live AI, integration and release (28 – 31 Dec)

| Owner | Tasks |
|---|---|
| **B – Fareed** | **Automatic attendance from the seat zone**: check-in at first detection, check-out after 30 minutes absent (ATND-02) · breaks of 5 minutes or more (ATND-05) · entry/exit headcount (ATND-06) · browser webcam mode with skeleton overlay (CAMR-06) · live status board screen (DASH-04) · **AI measurement round 1** on the test clips (POST-01, POST-03) |
| **C – Umair** | Live camera view for Super Admin and the branch manager, with a log entry for every view (CAMR-07, AUTH-07) · camera offline detection (CAMR-03) · live status updates · automated tests for attendance rules and permissions · apply new database migrations to the staging database (Neon) before merging |
| **A – Hamza** | Live monitoring screen: skeleton overlay, posture, status, duration, break time (CAMR-06, 07) · responsive and PWA polish (PWA-02) · user-manual draft for the Phase 2 features · full click-through test on phone, tablet and desktop |
| **All** | Integration test of the whole flow · fix bugs · update this file and `docs/PHASE-1.md` style checklist · tag `phase-2-complete` and publish the release on **Thu 31 Dec** |

**Done when:** a person sitting at a seat on the simulated camera is checked in automatically, the live status board shows Working and then Idle, and everything from Parts 2.1 to 2.3 still works on staging.

### Part 2.4 backend is ready: API for the AI and the app

The backend half of automatic attendance (ATND-02, 05, 06) is done too, because it has to live in `backend/`: Fareed's AI only sends results, the backend applies the rules. All paths under `/api/v1`.

**For Fareed (AI service, header `Authorization: Bearer <SERVICE_TOKEN>`, token in the git-ignored `ai/.env`):**

| What to send | Endpoint | What the backend does |
|---|---|---|
| Posture and activity per minute for each seat zone (already built) | `POST /ai/posture-events` | Seat results with `activity` working, idle or inactive mean "seen at the seat"; `absent` means not seen. First detection in the shift = check-in (labelled camera); absent 30 minutes = check-out at the last detection (undone if the person comes back); at most the shift end. Each absence of 5+ minutes = a break. Only for employees who accepted the monitoring notice |
| Every 30–60 s per camera: frames analysed | `POST /ai/camera-heartbeat {heartbeats: [{camera_id, frames_analysed, period_seconds}]}` · Python: `BackendSink.heartbeat(camera_id, frames, seconds)` | Online / Degraded (below half of 1 / frame interval for 2 min) / Offline (no frames for 2 min). Going Offline alerts the Super Admin and the branch manager |
| People through Entry/Exit zones since the last call | `POST /ai/zone-counts {counts: [{camera_id, zone_id, entered, exited}]}` · Python: `BackendSink.zone_count(...)` | Adds them to today's headcount. Only Entry/Exit zones are accepted |

**For Hamza and Fareed (screens):**

| Screen | Endpoints |
|---|---|
| Camera list with health | `GET /camera-health` (or `GET /cameras`): `status` online, degraded, offline; `last_seen_at`, `last_fps`. Poll every 10 s |
| Live camera view (CAMR-07) | `POST /cameras/{id}/live-view` → `mode`: `relay` (play `playback_url` as HLS), `simulated` (play the demo video) or `unavailable` (show `message`). When the viewer closes, `POST /cameras/{id}/live-view/{view_id}/end`. Only the Super Admin and that branch's manager may watch; every view is logged (`GET /camera-views` for the Super Admin) |
| Live monitoring and status board | `GET /live/status` now also gives `check_in_source` and today's `break_minutes` |
| Attendance screens | Each entry now has `break_minutes`, `break_count`, `break_over_minutes` (flag when above 0) and `last_detected_at`; the daily summary rows have `break_minutes` and `check_in_source` |
| Headcount (ATND-06) | `GET /headcount?branch_id=&date=` → per branch: entered, exited, inside, per zone |

On staging, live IP-camera video is not possible (no relay server on Vercel), so the view returns `unavailable` for RTSP cameras; with the final server's MediaMTX relay (`MEDIA_RELAY_URL`) it returns a playable address. A simulated camera's video plays once `SIMULATED_VIDEO_BASE_URL` points to where the demo videos are published.

## Working rules for Phase 2

- **API first:** Umair publishes an endpoint (visible at `/docs` on the staging API) before Hamza and Fareed build on it. If an endpoint is late, build the screen with dummy data and connect it afterwards.
- **Ownership:** each member works in their own folder. Fareed's camera screens live in `app/lib/features/cameras/` so they do not clash with Hamza's files.
- **Pull requests:** every piece of work goes in through a pull request on your own branch (`a/…`, `b/…`, `c/…`); Ali merges it.
- **Migrations:** a change that needs a new database table or column needs an Alembic migration, applied to Neon before the pull request is merged.

## Known limits on the free staging setup

- **No WebSocket on Vercel:** on staging, live screens refresh by asking the API every 5 to 10 seconds. Real push over WebSocket comes with the final server (Phase 3 / delivery).
- **The AI service does not run on Vercel:** it runs on a PC (later a VPS or the client's server) and sends events to the staging API over the internet.
- **Camera live video (RTSP) needs a relay** (MediaMTX) on a server; on staging the simulated camera and the browser webcam are used instead.

## Progress

Tick the boxes as work is merged. Dates are filled in when a part is completed.

- [ ] **Part 2.1** – People, shifts and camera set-up (due 19 Dec) · completed: –
  - [x] C – Umair: backend for accounts, password links, roles, shifts, holidays, cameras, zones and seats · **done 14 Dec 2026** (built ahead of schedule; 91 automated tests pass; live on staging)
  - [ ] A – Hamza: users and roles screen, profile and password screens, set/reset-password screens, monitoring notice, employee form and profile, departments
  - [ ] B – Fareed: cameras and zones screen, seat-zone logic, camera health checker
- [ ] **Part 2.2** – Attendance, leave and the AI event pipeline (due 23 Dec) · completed: –
  - [x] C – Umair: backend for check-in/out, corrections, late/early minutes, end-of-day job, leave, daily summary and calendar, documents, AI posture-event endpoint · **done 14 Dec 2026** (built ahead of schedule; 152 automated tests pass; live on staging)
  - [ ] A – Hamza: check-in/out with webcam presence check, calendar and daily summary, shifts, holidays and leave screens, Documents tab
  - [ ] B – Fareed: simulated camera service, sending posture events to the endpoint, frame interval, confidence rule
- [ ] **Part 2.3** – Tasks, notifications, dashboards and per-minute AI (due 27 Dec) · completed: –
  - [x] C – Umair: backend for tasks (board moves, comments, attachments, overdue, reminders, statistics), announcements, notification centre and reminders, live status, employee and HR dashboards · **done 15 Dec 2026** (built ahead of schedule; 175 automated tests pass)
  - [ ] A – Hamza: task board and detail, announcements, notification centre, employee and HR dashboards
  - [ ] B – Fareed: per-minute posture and activity, threshold profiles, seat-zone mapping
- [ ] **Part 2.4** – Live AI, integration and release (due 31 Dec) · completed: –
  - [x] C – Umair: backend for live camera view with a log of every view, camera health and offline alert, automatic attendance and breaks from the AI's seat results, entry/exit headcount, more automated tests (10 hand-calculated attendance cases, a permission table for all four roles) · **done 15 Dec 2026** (217 automated tests pass)
  - [ ] B – Fareed: send heartbeats and entry/exit counts, browser webcam mode, live status board screen, AI measurement round 1
  - [ ] A – Hamza: live monitoring screen, responsive polish, user manual draft, click-through test
- [ ] Tag `phase-2-complete` and GitHub Release · completed: –
