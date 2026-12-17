# DEMPO product roadmap (to 18 January 2027)

DEMPO ships as a complete product a company can set up and use on day one. Everything is built by
**Fri 15 Jan 2027**, polished on 16 – 17 Jan, and the **final test runs on Mon 18 Jan 2027**.
A part is finished only when it is on staging, tested, and checked on phone and desktop.
Each phase ends with a demo, a Git tag and a clean zip without passwords or keys.

## Phase 1 – Foundation (done, 14 – 15 Dec)

| Part | What | Status |
|---|---|---|
| 1.1 | Repository, CI, staging (Vercel + Neon), login, roles, branches, employees, installable PWA | Done |

## Phase 2 – Workforce core and product shell (15 – 26 Dec)

| Part | Dates | What | Status |
|---|---|---|---|
| 2.1 – 2.4 | 15 Dec | Backend: accounts and permissions, shifts, holidays, attendance, leave, documents, tasks, announcements, notifications, live status, camera health, automatic attendance, headcount | Done |
| 2.5 | 16 – 17 Dec | Design system and app shell: light and dark theme, grouped sidebar, breadcrumb top bar, Ctrl+K search, notification bell, toasts, skeleton loaders, empty states, phone/tablet/desktop layouts | Done |
| 2.6 | 18 – 19 Dec | People: company setup wizard, employee list and profile, Excel/CSV import, invite by email, users and roles editor, documents, settings centre | Done 15 Dec |
| 2.7 | 20 – 22 Dec | Time: check-in/out with office-network rule, attendance calendar, timesheets and overtime, leave, shifts and holidays | Done 15 Dec (timesheets and overtime totals move to 4.3) |
| 2.8 | 23 – 24 Dec | Work: task board, announcements, notification centre, dashboards, audit log | Done 15 Dec |
| 2.9 | 25 – 26 Dec | Full Phase 2 test; demo and tag `phase-2-complete` | Done 15 Dec |

## Phase 3 – Identity, cameras, AI and live monitoring (27 Dec – 5 Jan)

| Part | Dates | What |
|---|---|---|
| 3.1 | 27 – 29 Dec | Face backend: enrolment, 128-number face code (encrypted, no photo kept), one face per account, liveness, matching, mismatch alerts **(done 15 Dec)** |
| 3.2 | 30 – 31 Dec | Face screens: enrolment, face check-in/out, branch rule (face / face or button / button), kiosk mode, HR face reset **(done 15 Dec; live-webcam test pending)** |
| 3.3 | 27 Dec – 2 Jan | AI service: per-minute posture and activity, thresholds, simulated cameras, browser webcam mode, heartbeats and entry/exit counts **(done 15 Dec; rules aligned with Annex B in 3.5)** |
| 3.4 | 1 – 3 Jan | Live monitoring: cameras and seat zones, live status board, live screen and webcam viewing (WebRTC), "you are being viewed" banner **(done 15 Dec; tested on two real laptops 16 Dec)** |
| 3.5 | 4 – 5 Jan | AI measurement round 1, AI threshold profiles (POST-04), full Phase 3 test; demo 6 Jan, tag `phase-3-complete` **(done 16 Dec)** |

## Phase 4 – Intelligence, reports and production (6 – 12 Jan)

| Part | Dates | What |
|---|---|---|
| 4.1 | 6 – 7 Jan | Daily efficiency score (Annex B), breakdown, rankings, top performer, goal progress **(done 17 Dec)** |
| 4.2 | 8 Jan | Alerts: inactivity, bad posture, score drop, late, face mismatch, overwork; email and browser push **(done 17 Dec; closed-browser push and real e-mail wait for SMTP and keys)** |
| 4.3 | 9 – 10 Jan | Five reports (PDF, CSV, Excel), AI suggestions and summaries, webhooks **(done 17 Dec; language-model summary waits for a key)** |
| 4.4 | 11 – 12 Jan | Wall display mode, VPS with Docker, video relay and TURN, real-time updates, backups; AI round 2; demo 11 Jan **(built 17 Dec; real server install and phone push to be tested on the final server)** |

## Phase 5 – Finish, test and hand over (13 – 18 Jan)

| Part | Dates | What |
|---|---|---|
| 5.1 | 13 Jan | Feature freeze, tag `phase-4-complete` |
| 5.2 | 14 – 15 Jan | Test every requirement ID, load test (100 users), security check, fixes |
| 5.3 | 16 – 17 Jan | Polish, user manual, admin and deployment guide, clean demo data, rehearsal |
| 5.4 | **18 Jan** | **Final test of the whole product**, same-day fixes, tag `v1.0`, handover |
