# DEMPO – Digital Employee Management & Performance Optimization

An employee management and performance system for companies with several branches. Office cameras and AI measure
attendance, activity and sitting posture, and every employee gets a daily efficiency score from 0 to 100.
Delivered as one web app that installs as a **PWA** on Windows, macOS, Linux, Android and iPhone/iPad.

| Part | Folder | Technology | Owner |
|---|---|---|---|
| App (PWA) | [`app/`](app/) | Flutter Web (Dart) | A – Hamza Rasheed |
| AI vision service | [`ai/`](ai/) | Python, YOLOv8-Pose, OpenCV | B – M. Fareed |
| Backend API | [`backend/`](backend/) | Python, FastAPI, SQLAlchemy, Alembic | C – M. Umair Nadeem |
| Database | – | PostgreSQL (Neon on staging), Redis | C |
| Deployment | [`docker-compose.yml`](docker-compose.yml), [`infra/`](infra/) | Docker, Nginx, MediaMTX | C |

## Project timeline

Full plan with every part: [docs/ROADMAP.md](docs/ROADMAP.md).

| Phase | Dates | Status |
|---|---|---|
| **Phase 1** – Foundation | 14 – 15 Dec 2026 | **Completed** 13 Dec 2026 · [Checklist](docs/PHASE-1.md) · [Release `phase-1-complete`](../../releases/tag/phase-1-complete) |
| **Phase 2** – Workforce core and product shell | 15 – 26 Dec 2026 | **In progress**: backend 2.1 – 2.4 and the design system 2.5 done · [Plan](docs/PHASE-2.md) |
| **Phase 3** – Identity, cameras, AI and live monitoring | 27 Dec 2026 – 5 Jan 2027 | Planned |
| **Phase 4** – Intelligence, reports and production | 6 – 12 Jan 2027 | Planned |
| **Phase 5** – Finish, test and hand over | 13 – 18 Jan 2027 | Planned · **final test 18 Jan 2027** |

Each phase ends with a Git tag and a GitHub Release (`phase-1-complete` to `phase-4-complete`, then `v1.0`), so the
code of every finished phase can be opened exactly as it was when the phase was completed.

## Staging (live)

| What | Address |
|---|---|
| Website (installable PWA) | https://dempo-app.vercel.app (also https://dempo-staging.vercel.app) |
| API | https://dempo-api-staging.vercel.app · docs: https://dempo-api-staging.vercel.app/docs |
| Database | Neon project `dempo` (AWS Singapore) |

Deploys are automatic: a commit on `main` that changes `backend/` redeploys the API, and one that changes
`app/` rebuilds and redeploys the website (Vercel builds Flutter with `app/tool/vercel-build.sh`).
On Vercel's free plan only the repository owner's commits deploy, so members open pull requests and the owner
merges them with **Create a merge commit**. Database migrations are not run on Vercel: run
`alembic upgrade head` against the staging database before merging a change that needs one.

## Run locally

### Option A – Docker (recommended)

Needs [Docker Desktop](https://www.docker.com/products/docker-desktop/).

```bash
docker compose up --build
```

- API: http://localhost:8000 · API docs: http://localhost:8000/docs
- PostgreSQL on `localhost:5432` (user/password/database: `dempo`), Redis on `localhost:6379`
- Demo data is loaded automatically.

### Option B – Backend without Docker (SQLite)

Needs Python 3.12.

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
```

Run the tests with `pytest`.

## Demo accounts (dummy data)

All demo accounts use the password set in `SEED_PASSWORD` (see [`backend/.env.example`](backend/.env.example)).

| Email | Role | Branch |
|---|---|---|
| admin@dempo.test | Super Admin | Lahore Head Office |
| hr@dempo.test | HR Manager | Lahore Head Office |
| manager.lahore@dempo.test | Branch Manager | Lahore Head Office |
| manager.karachi@dempo.test | Branch Manager | Karachi Branch |
| manager.islamabad@dempo.test | Branch Manager | Islamabad Branch |
| employee@dempo.test | Employee | Lahore Head Office |

The seed also creates 3 branches, 9 departments and 24 employees. Names, CNICs and photos
([pravatar.cc](https://pravatar.cc)) are dummy data.

## API overview (Phase 1 and Phase 2 so far)

| Method | Path | Purpose | Requirement |
|---|---|---|---|
| POST | `/api/v1/auth/login` | Sign in, returns access (15 min) and refresh token (7 days, 30 with "Remember me") | AUTH-02, AUTH-03 |
| POST | `/api/v1/auth/refresh` | New token pair; the old refresh token stops working | AUTH-02 |
| POST | `/api/v1/auth/logout` | Revoke the refresh token | – |
| GET | `/api/v1/auth/me` | Signed-in user, role, permissions, branch | AUTH-04 |
| GET/POST | `/api/v1/branches` | List (scoped) / create branches | BRCH-01, BRCH-02 |
| GET/PATCH/DELETE | `/api/v1/branches/{id}` | Detail / edit / delete (only without employees) | BRCH-01 |
| POST | `/api/v1/branches/{id}/deactivate` · `/activate` | Change branch status | BRCH-01 |
| GET/POST/PATCH/DELETE | `/api/v1/departments` | Departments per branch | EMPL-04 |
| GET/POST | `/api/v1/employees` | List with search, filters, pagination (10/25/50) / add | EMPL-01, EMPL-02 |
| GET/PATCH | `/api/v1/employees/{id}` | Detail / edit / deactivate | EMPL-02 |
| GET | `/api/v1/roles` | Roles and permissions | AUTH-10 |
| GET | `/api/v1/audit-logs` | Audit log | AUTH-07 |
| GET | `/api/v1/dashboard/summary` | Headline counts for the dashboard | DASH-01 |
| POST | `/api/v1/auth/forgot-password` · `/reset-password` | Emailed one-time link (30 min); the same link type sets the first password of a new account | AUTH-01, AUTH-05 |
| PATCH | `/api/v1/auth/me` · POST `/auth/change-password` | Edit my name, phone, photo; change my password | AUTH-06 |
| GET/POST | `/api/v1/auth/monitoring-notice` · `/accept-monitoring-notice` | Monitoring notice on first login | AUTH-11 |
| GET/POST/PATCH | `/api/v1/users` · `/users/{id}` | Accounts: create (sends set-password email), list, edit | AUTH-01, AUTH-06 |
| POST | `/api/v1/users/{id}/deactivate` · `/activate` · `/resend-setup` | Deactivate / reactivate, resend the set-password email | AUTH-08 |
| GET/POST/PATCH/DELETE | `/api/v1/roles` · `/roles/permissions` | Roles and permission checkboxes, custom roles | AUTH-10 |
| GET/POST/PATCH/DELETE | `/api/v1/shifts` | Shifts per branch; an employee's `shift_id` | ATND-01 |
| GET/POST/DELETE | `/api/v1/holidays` | Holidays per branch and year | ATND-08 |
| GET/POST/PATCH/DELETE | `/api/v1/cameras` · `/cameras/{id}/zones` · `/cameras/zones/{id}` | Cameras, connection test, zones, seat assignment | CAMR-01, 02, 05, 08 |
| GET | `/api/v1/attendance/today` | My day: shift, day type, record, which buttons to show | ATND-03 |
| POST | `/api/v1/attendance/check-in` · `/check-out` | Manual check-in (with webcam presence flag) / check-out | ATND-03, ATND-04 |
| GET/POST | `/api/v1/attendance` | List entries (filters, pages) / manager or HR adds a missing entry | ATND-03 |
| PATCH | `/api/v1/attendance/{id}` | Correct an entry; reason required, audited | ATND-03 |
| GET | `/api/v1/attendance/daily` · `/attendance/calendar` | Daily summary of a branch / monthly calendar of one employee | ATND-07 |
| POST | `/api/v1/attendance/close-day` | End-of-day job: Absent marks, open check-ins closed (also runs nightly by Vercel Cron) | ATND-10 |
| GET/PUT | `/api/v1/leave/policy` · GET `/leave/balance` | Yearly leave days per type (annual 14, sick 8, casual 10) / balances | ATND-09 |
| GET/POST | `/api/v1/leave/requests` · `/{id}/approve` · `/reject` · `/cancel` | Leave requests and decisions (no self-approval; reject needs a comment) | ATND-09 |
| GET/POST/DELETE | `/api/v1/employees/{id}/documents` · `/{doc}/download` | Employee documents: PDF/JPG/PNG, 10 MB, 50 per employee | EMPL-05 |
| POST | `/api/v1/ai/posture-events` | AI service sends posture events (`Bearer` service token) | POST-06, AUTH-11 |
| GET | `/api/v1/posture-events` | Stored posture events | POST-06 |
| GET/POST | `/api/v1/tasks` · GET `/tasks/stats` | Task board and list (filters, overdue) / create and assign / completed and on-time % | TASK-01, 04, 05 |
| GET/PATCH/DELETE | `/api/v1/tasks/{id}` | Task with comments / edit / delete | TASK-01 |
| POST | `/api/v1/tasks/{id}/move` | Board move; only the allowed moves work | TASK-02, TASK-03 |
| POST | `/api/v1/tasks/{id}/comments` · `/attachments` | Comments; up to 5 attachments of 10 MB (PDF/JPG/PNG) | TASK-01, TASK-03 |
| GET/POST/PATCH | `/api/v1/announcements` · `/manage` · `/{id}/withdraw` | Announcements for me / to manage; audience all, branch or role; expiry | ANNC-01 |
| GET/POST | `/api/v1/notifications` · `/unread-count` · `/{id}/read` · `/read-all` | Notification centre: All, Unread, Alerts, Reminders; reminders for check-in and tasks due | ALRT-09 |
| GET | `/api/v1/live/status` | Live status board (poll every 10 s) | DASH-04 |
| GET | `/api/v1/dashboard/me` · `/dashboard/hr` | Employee dashboard / HR dashboard | DASH-02, DASH-03 |
| POST | `/api/v1/ai/camera-heartbeat` · `/ai/zone-counts` | AI service: frames analysed per camera; people through Entry/Exit zones (service token) | CAMR-03, ATND-06 |
| GET | `/api/v1/camera-health` | Online, Degraded (rate below half for 2 min) or Offline (no frames for 2 min); offline alert to managers | CAMR-03 |
| POST | `/api/v1/cameras/{id}/live-view` · `/live-view/{view}/end` | Watch a camera live (Super Admin, the branch's manager); every view logged | CAMR-07, AUTH-07 |
| GET | `/api/v1/camera-views` | Log of live views | CAMR-07 |
| GET | `/api/v1/headcount` | People inside each branch today, from Entry/Exit zones | ATND-06 |
| GET | `/health` | Health check | NFR-08 |

Attendance rules (Annex B): *late* = check-in after shift start + grace (default 10 min), and `late_minutes` are counted **from shift start**; early exit = minutes before shift end. Days and shifts use `TIMEZONE=Asia/Karachi`. Automatic attendance (ATND-02, ATND-05): the AI's seat-zone results check the employee in at the first detection in the shift, out at the last detection once absent 30 minutes (at most the shift end), and every absence of 5 minutes or more is a break. On the Vercel staging API a request body is limited to about **4.5 MB**, so documents above that size are refused there even though the app limit is 10 MB.

### Security built in

- Passwords hashed with Argon2; rule: 8+ characters with upper case, lower case and a digit (AUTH-09)
- Login follows the FYP decision table; account locks for 15 minutes after 5 failed attempts (AUTH-03)
- Every request checks the role's permissions and branch scope on the server (AUTH-04)
- CNIC stored encrypted (NFR-02)
- Logins and data changes written to the audit log (AUTH-07)

## Repository structure

```
├── app/                Flutter web app (PWA)
├── backend/            FastAPI API, database models, migrations, tests
├── ai/                 YOLOv8-Pose vision service
├── infra/              Nginx, MediaMTX and deployment configuration
├── docs/               Plans, manuals, diagrams, test report
└── docker-compose.yml  Local development stack
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the team's GitHub workflow.
