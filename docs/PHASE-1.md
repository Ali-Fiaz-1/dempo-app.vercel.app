# Phase 1 – Foundation (Mon 14 – Tue 15 Dec 2026)

**Status:** completed on **13 December 2026** (live staging published 14 December 2026; deadline was 15 December 2026) · Next: [Phase 2](PHASE-2.md), starting 16 December 2026

Phase 1 is split into three parts, one per owner. The phase is done when every box below is ticked
and the `phase-1` tag is pushed.

## Part 1 – Backend, database and infrastructure (C – M. Umair Nadeem)

- [x] Repository structure, README, `.gitignore`, `.gitattributes`, CONTRIBUTING
- [x] GitHub Actions CI: lint and tests for the backend
- [x] FastAPI project: settings from `.env`, OpenAPI docs at `/docs`, health check (NFR-08)
- [x] Docker Compose: PostgreSQL 16, Redis 7, backend
- [x] Database models and first Alembic migration: roles, users, refresh tokens, branches, departments, employees, audit log
- [x] Login with JWT access token (15 min) and refresh token (7 / 30 days), rotation and logout (AUTH-02)
- [x] FYP decision table and 15-minute lock-out after 5 failed logins (AUTH-03)
- [x] Four roles with permissions and branch scope checked on the server (AUTH-04)
- [x] Argon2 password hashing and password rule (AUTH-09)
- [x] Audit log for logins and data changes (AUTH-07)
- [x] Branches: list, create, edit, activate/deactivate, delete only when empty (BRCH-01, BRCH-02)
- [x] Departments per branch (EMPL-04)
- [x] Employees: list with search, filters and pagination 10/25/50; add and edit; auto employee ID; CNIC encrypted (EMPL-01, EMPL-02)
- [x] Dashboard summary counts, roles list, audit log list
- [x] Seed script with dummy data: 4 roles, 3 branches, 9 departments, 6 accounts, 24 employees
- [x] Automated tests for login, permissions, branches and employees

## Part 2 – Flutter app and PWA (A – Hamza Rasheed)

- [x] Flutter web project (Flutter 3.50, material_ui) with feature folders, Riverpod, go_router, Dio API client with token refresh
- [x] Dark theme based on the Figma designs
- [x] PWA: manifest, icons (incl. maskable and Apple), splash, own service worker with offline page
- [x] Login (remember me, show password, lock-out messages, demo accounts) and Forgot password screens
- [x] Role-based app shell: sidebar on desktop, rail on tablet, bottom bar on phone
- [x] Dashboard per role with the summary counts
- [x] Branches: cards with counts, detail with departments, add/edit and activate/deactivate (Super Admin)
- [x] Employees: table (desktop) / list (phone), search, branch/department/status filters, pagination 10/25/50, detail
- [x] My profile: role, access scope, permissions, sign out
- [x] CI job that analyzes, tests and builds the web app

## Part 3 – AI vision service (B – M. Fareed)

- [x] AI service project: structure, requirements, Dockerfile, Compose profile
- [x] YOLOv8n-Pose on a sample video: people detected, 17-point skeleton drawn
- [x] Simulated camera: a video file played in a loop as a live camera; frame interval 1–10 s
- [x] First-draft posture rules (torso lean, head forward, Uncertain below confidence 0.5)
- [x] Posture events written to JSON lines; `--send` posts them to the backend (endpoint arrives in Phase 2, POST-06)
- [x] Dummy test clip generated from the Ultralytics sample images
- [x] Notes on camera angle and distance for test clips (`ai/samples/README.md`)
- [x] Unit tests for posture rules and the simulated camera

## Verified on 13 Dec 2026

- Backend: 33 tests pass, lint clean, migration up/down/up and seed (run twice) on SQLite; live API checked over HTTP.
- App: `flutter analyze` no issues, 3 tests pass, release web build OK; signed in as Super Admin in the browser,
  dashboard, branches, employees (search, table) checked against the live API.
- AI: 10 tests pass, lint clean; demo detected up to 4 people per frame with skeletons and posture labels.
- PostgreSQL 16 on the development PC: migration up/down/up and seed (run twice); API and app run on it.
- GitHub Actions: backend (incl. PostgreSQL), AI and Flutter jobs all pass; deploy-web publishes the PWA build.
- Demo mode: one-click sign-in as Super Admin, HR Manager, Branch Manager and Employee, each checked in the browser.
- Not checked: `docker compose up` (Docker is not installed on the development PC).

## Compared with the Phase 1 plan (DEMPO Phase Plan PDF)

| Plan item | Owner | Status |
|---|---|---|
| Repository, structure, README, `.gitignore` | A | Done |
| Branch protection on `main` | A | Open: needs GitHub Pro or a public repo for a private repository |
| Add B and C as collaborators | A | Open: waiting for the members' GitHub usernames |
| GitHub Actions CI | A | Done (backend, AI, Flutter) |
| Flutter project, theme, PWA, login, forgot password, app shell, dashboards | A | Done |
| Branches and Employees screens connected to the API | A | Done |
| AI project, YOLOv8n-Pose skeleton on a video, simulated camera | B | Done |
| Script that sends a posture event to the backend | B | Done on the AI side (`--send`); the receiving endpoint is Phase 2 (POST-06) |
| 3–5 real test clips with consent | B | Done: 5 free Pexels office clips (model-released), see `ai/samples/README.md` |
| Note on camera angle and distance | B | Done (`ai/samples/README.md`) |
| FastAPI, settings, OpenAPI docs, Docker Compose | C | Done (Compose not run locally) |
| Tables, migration, JWT login, roles and branch checks, Argon2 | C | Done |
| Branch and employee APIs, seed data | C | Done |
| Each member's work merged from their own account | All | Open: all work is under the project owner's account |
| Tag `phase-1` | All | Done (13 Dec 2026) |

## Done when

`docker compose up` starts everything → the Super Admin signs in → sees branches and employees →
the app installs as a PWA in Chrome → the AI script shows a skeleton on a video.
