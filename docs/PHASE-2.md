# Phase 2 – Workforce core, cameras & AI (Wed 16 – Thu 31 Dec 2026)

**Status:** next, starts Wednesday 16 December 2026 · **Completed:** – (will be filled in when the `phase-2-complete` tag is created)

Phase 1 (completed 13 Dec 2026) delivered the foundation: login and roles, branches, employees, the installable
PWA, the AI skeleton demo and live staging. Phase 2 adds everything an HR system needs, plus cameras and AI working live.
Weekly pushes: Sun 20 Dec and Sun 27 Dec.

## What Phase 2 delivers

| Owner | Area | Main tasks (requirement IDs from the Requirements & Delivery Plan) |
|---|---|---|
| A – Hamza Rasheed | App (`app/`) | Users and roles screen (AUTH-10), employee add/edit and profile tabs (EMPL-02 to 05), monitoring notice (AUTH-11), **online check-in / check-out with webcam presence check**, attendance calendar, shifts, holidays and leave screens (ATND), task board (TASK-01 to 04), announcements and notification centre (ANNC-01, ALRT-09), employee and HR dashboards (DASH-02, DASH-03) |
| B – M. Fareed | AI and cameras (`ai/`) | Camera registration and zones (CAMR-01 to 05, 08), posture and activity per minute (POST-01 to 05, 07), automatic attendance from the seat zone (ATND-02, 05, 06), browser webcam mode (CAMR-06), live camera view (CAMR-07), live status board (DASH-04), AI measurement round 1 |
| C – M. Umair Nadeem | Backend (`backend/`) | Account emails and password reset (AUTH-01, 05), account lock and deactivation (AUTH-03, 08), audit log, full employee API with documents (EMPL-02 to 05), attendance engine and leave (ATND), tasks API (TASK), announcements and notifications, WebSocket channel, receiving posture events from the AI (POST-06) |

## Done when

An employee checks in online (webcam shows a person) or is detected at their seat on a simulated camera, then
attendance, late minutes and breaks appear on the calendar, posture and activity update live on the status board,
and tasks and leave work end to end. Tag `phase-2-complete` on Thu 31 Dec 2026.

## Progress

Tick the boxes as work is merged.

- [ ] A – Hamza: app screens listed above
- [ ] B – Fareed: cameras, zones and AI classification listed above
- [ ] C – Umair: backend APIs and engines listed above
- [ ] Tag `phase-2-complete` and GitHub Release
