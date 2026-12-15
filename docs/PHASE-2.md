# Phase 2 – Workforce core and product shell (15 – 26 Dec 2026)

**Status:** in progress · backend (Parts 2.1 – 2.4), the design system (Part 2.5) and the people screens (Part 2.6) are live on staging · **Completed:** – (filled in when the `phase-2-complete` tag is created)

The plan changed on 15 Dec 2026: DEMPO is now delivered as a complete product, with everything built by 15 Jan and the
final test on 18 Jan 2027. The whole plan, Phases 1 to 5, is in [ROADMAP.md](ROADMAP.md). From 15 Dec the remaining work
is built centrally; Hamza, Fareed and Umair review it, test it and present it.

Requirement IDs (AUTH-01, ATND-03 …) are from the *Requirements & Delivery Plan*.

## Parts

| Part | Dates | What | Status |
|---|---|---|---|
| **2.1 – 2.4** | done 14 – 15 Dec | Backend: accounts and permissions, shifts, holidays, attendance, leave, documents, tasks, announcements, notifications, live status, camera health, automatic attendance, headcount | **Done** (217 backend tests) |
| **2.5** | done 15 Dec | Design system and app shell: light and dark theme, grouped sidebar, breadcrumb top bar, Ctrl+K search, notification bell, toasts, loading placeholders, empty states, phone/tablet/desktop layouts | **Done** (16 app tests) |
| **2.6** | 18 – 19 Dec | People: company setup wizard, employee list and profile with documents, Excel/CSV import, invite by email, users and roles editor, monitoring notice, settings centre | Done 15 Dec |
| **2.7** | 20 – 22 Dec | Time: check-in/out with the office-network rule, attendance calendar and daily summary, timesheets and overtime, leave requests and approvals, shifts and holidays | Done 15 Dec (timesheet and overtime totals move to the reports in 4.3) |
| **2.8** | 23 – 24 Dec | Work: task board and detail, announcements, notification centre, employee and HR dashboards, audit log | Done 15 Dec |
| **2.9** | 25 – 26 Dec | Full Phase 2 test, fixes, demo, tag `phase-2-complete`, Phase 2 zip | Done 15 Dec |

Cameras, AI, face check-in and live monitoring moved to Phase 3 (27 Dec – 5 Jan); see [ROADMAP.md](ROADMAP.md).

## API reference for the screens

The backend for these screens is finished. Every endpoint is also listed with its fields at
https://dempo-api-staging.vercel.app/docs.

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

## Known limits on the free staging setup

- **No WebSocket on Vercel:** on staging, live screens refresh by asking the API every 5 to 10 seconds. Real push over WebSocket comes with the final server (Phase 3 / delivery).
- **The AI service does not run on Vercel:** it runs on a PC (later a VPS or the client's server) and sends events to the staging API over the internet.
- **Camera live video (RTSP) needs a relay** (MediaMTX) on a server; on staging the simulated camera and the browser webcam are used instead.

## Working rules

- **Pull requests:** contributions go in through a pull request on your own branch (`a/…`, `b/…`, `c/…`); Ali merges with **Create a merge commit**.
- **Migrations:** a change that needs a new table or column needs an Alembic migration, applied to Neon before it is merged.
- **Done means:** on staging, automated tests pass, and checked on phone and desktop in both themes.

## Progress

- [x] **Parts 2.1 – 2.4 backend** · completed 15 Dec 2026 (217 automated tests, live on staging)
- [x] **Part 2.5** design system and app shell · completed 15 Dec 2026 (commit `83621a3`, live on staging)
- [x] **Part 2.6** people screens · completed 15 Dec 2026 (commit `112549e`)
- [x] **Part 2.7** time screens · completed 15 Dec 2026 (timesheet and overtime totals move to the reports in Part 4.3)
- [x] **Part 2.8** work screens · completed 15 Dec 2026
- [x] **Part 2.9** full test, tag `phase-2-complete` and zip · completed 15 Dec 2026 (backend, 18 app tests and strict analyze all pass; live checked)
