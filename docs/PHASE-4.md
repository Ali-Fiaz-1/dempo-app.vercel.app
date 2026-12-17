# Phase 4 – Intelligence, reports and production

## Part 4.1 – Efficiency score (done 17 Dec 2026)

Requirements: SCOR-01 to SCOR-08, Annex B.3.

### How a day is scored

For one employee on one working day (leave, holidays and weekly offs are not scored):

| Part | Formula |
|---|---|
| Attendance | 100 × minutes present inside the shift / scheduled shift minutes, at most 100 |
| Active time | 100 × Working minutes / (present minutes − break allowance), at most 100 |
| Posture | 100 × Good minutes / (Good + Bad). Uncertain minutes are left out |
| Tasks | 100 × tasks done on time / tasks due that day. No task due: left out |

Score = Σ(weight × part) / Σ(weights of the parts that are included), one decimal. Worked example 90/80/70/100 with
25/35/15/25 gives 86.0 (`test_worked_example_from_annex_b`).

- **No camera data** that day (field duty, no seat zone): Active time and Posture are left out, the weights re-balance,
  and the camera coverage shows 0 % (SCOR-08).
- **Live and final** (SCOR-05): during the shift, attendance is measured against the shift minutes so far and only
  tasks already due count. A live score is recomputed when it is older than 60 seconds. One hour after the shift end it
  is marked Final.
- **Breakdown** (SCOR-04): each part's value, weight and points (the points add up to the score exactly), plus reasons
  such as "late 22 min", "idle 48 min", "bad posture 41 min", "1 of 2 tasks on time". The employee and their manager
  both see it.
- **Branch score** (SCOR-03): the average of that day's employee scores; people on leave or holiday have no score, so
  they are not counted.
- **Rankings** (SCOR-06): top 10 and bottom 10 for a day, week or month, per branch (managers) or company-wide.
- **Bands and low performers** (SCOR-07): Excellent ≥ 85, Good ≥ 70, Needs improvement ≥ 50, Low below; low performer
  below 70. All editable.
- **Goal progress**: a monthly goal score (default 80). Progress = month average / goal.

### Score rules (SCOR-02)

Settings → Scoring. The Super Admin sets weights (total 100), bands, the low-performer limit and the goal, and picks the
date they apply from. Saved scores keep the rule they were made with; **Recalculate** re-scores a date range (at most 3
months) with the rule valid on each day. Both actions are audit-logged (`score_rule_saved`, `scores_recalculated`).
Changing the weights in the old weights form also makes a rule from today.

### Code

| Where | What |
|---|---|
| `backend/app/services/scoring.py` | The formulas, live/final, rules by date, recalculate |
| `backend/app/api/routes/scores.py` | `/scores`, `/scores/me`, `/scores/employee/{id}`, `/scores/rankings`, `/scores/goals`, `/scores/me/goal`, `/score-rules`, `/scores/recalculate` |
| `backend/app/models/score.py` | `score_rules`, `daily_scores` (migration 0011) |
| `app/lib/features/scores/` | Scores page (rankings, daily scores, goal progress, my score), breakdown dialog, Scoring settings tab, dashboard cards |
| `backend/tests/test_scores.py` | 12 tests, including the hand check of a breakdown |

Scores are computed when someone asks for them and then stored, so no background job is needed on Vercel.

## Part 4.2 – Alerts (done 17 Dec 2026)

Requirements: ALRT-01 to ALRT-10 (ALRT-08 partly, see below).

| Alert | Severity | Fires when | Told |
|---|---|---|---|
| Inactivity | Critical | state Inactive (no movement 15 min, setting) | the employee, the branch manager (also e-mailed) |
| Bad posture | Medium | Bad posture 10 minutes in a row (setting) | the employee, with advice |
| Score drop | High | live score 15 points or more below the 7-working-day average, at mid-shift and at shift end | the branch manager |
| Camera offline | Medium | no frames for 2 minutes (3.4) | Super Admin, branch manager |
| Restricted zone | High | a person stays 3 frames in a row inside a restricted zone (AI service) | branch manager, Super Admin |
| Late arrival | Low | checked in after the grace period | branch manager |
| Face mismatch | High | a face check-in did not match (3.1) | branch manager, Super Admin, HR |
| Overwork | Medium | still at the seat 60 minutes after the shift ends | the employee, the branch manager |

- **One alert per trigger (ALRT-10):** the same type for the same employee (or the same camera or zone) is not raised again
  within the repeat limit (30 min). Score drop, late and overwork also use one alert per day and point.
- **Delivery (ALRT-01):** every alert is saved first, then appears in each recipient's notification centre. The app polls
  the counter every 10 s, so it reaches an open app within 10 s. A pop-up is shown by the browser when the user allowed
  browser notifications (Alerts page, "Turn on").
- **History (ALRT-07):** Alerts page, filters for type, severity, date, employee and open/acknowledged. Acknowledge stores who
  and when and is audit-logged. A Branch Manager sees their branch, HR and the Super Admin everything, an employee only
  their own inactivity, posture and overwork alerts.
- **Settings:** Settings > Alerts (all limits and the critical e-mail switch).
- **When rules run:** posture rules run when the AI sends results. Score drop, late and overwork run when a manager's app
  asks for notifications (at most once a minute) and at `POST /alerts/run` (the scheduler on the final server, Part 4.4).
- **AI service:** `RestrictedZoneWatcher` and `POST /ai/zone-alerts` (nobody is identified).

Not done yet in 4.2: real Web Push to a closed browser or an installed phone app (needs VAPID keys and a service worker) and
the actual sending of e-mail (needs SMTP details). Critical e-mails are written to the log until SMTP is set.

Code: `backend/app/services/alerts.py`, `backend/app/api/routes/alerts.py`, `backend/app/models/alert.py` (migration 0012),
`app/lib/features/alerts/`, tests `backend/tests/test_alerts.py`, `app/test/alerts_test.dart`, `ai/tests/test_runner.py`.

## Part 4.3 – Reports, AI suggestions and webhooks (done 17 Dec 2026)

Requirements: REPT-01 to REPT-05, AGNT-01 to AGNT-03 and AGNT-05; AGNT-04 only as the template summary (see below).

**Reports hub** (`/reports`, nav "Reports"). Seven reports, each with a date range (up to 3 months) and a branch filter, shown as a
table and exported to PDF, Excel or CSV from the same data, so the exported totals match the screen. Branch managers see their
branch, HR and Super Admin everyone, an employee only themselves. Every export is audit-logged.

| Report | Rows |
|---|---|
| Performance | one per employee: days scored, average, band, the 4 parts, lowest and highest day, 7-day trend and expected score |
| Employee | one per employee: days present, late and absent days, average score, tasks due and done |
| Attendance | every attendance record (times, status, late, early exit, present and break minutes, source) |
| Tasks | tasks due in the period with status, on time and overdue |
| Posture | per employee: minutes seen, good / bad / uncertain share, working, idle and absent minutes |
| Posture log (REPT-05) | the event log, newest 5000, with camera and reasons |
| Branches (REPT-02) | branch comparison: employees, average, top and lowest employee |

Rankings (REPT-03) and trends (REPT-01) stay on the Scores screen from 4.1.

**AI suggestions** (`/suggestions`). The 11 rules of Annex B.4 run on demand ("Check now") and by `POST /suggestions/run` (the
nightly run comes with the scheduler in 4.4). Each suggestion has a priority, the evidence (numbers and dates) and the recommended
action. One suggestion per rule, subject and ISO week. A manager can mark it Accepted, Dismissed or Done with a note; every change is
kept in its history and in the audit log. Managers see their branch only.

**Prediction (AGNT-03).** Linear trend of the last 14 scored days (at least 7). Expected score 7 working days after the last day;
Improving when the trend gains 2 points or more over 7 days, Declining when it loses 2 or more, otherwise Stable. An employee sees
their own on the dashboard; the Performance report shows it for everyone.

**Summary (AGNT-04).** The Performance and Branch reports show a summary of at most 150 words written from a template from the
aggregated numbers. Calling a language-model API is not built: no key exists yet. The template is the fallback the requirement asks
for, so the key can be added later without changing the screens.

**Webhooks** (Settings > Webhooks, Super Admin). When an alert or an AI suggestion is created, DEMPO sends a JSON call to each
active webhook that listens to it. The call is signed (`X-DEMPO-Signature: sha256=<HMAC of the body>`, secret shown once when the
webhook is added). Only https addresses that point to public servers are accepted (checked again on every call), a failing receiver
never blocks an alert, and the last result is shown. A test call can be sent from the screen.

Not measured yet: REPT-02's "500 employees, one month, within 30 seconds". It will be measured on the final server (4.4) with
generated data.

Code: `backend/app/services/reports.py`, `export.py`, `agent.py`, `webhooks.py`; routes `reports.py` and `suggestions.py`; migration
0013; `app/lib/features/reports/`, `app/lib/features/suggestions/`; tests `backend/tests/test_reports.py`, `app/test/reports_test.dart`.

## Part 4.4 – Operations: scheduler, Web Push, wall display, deployment, backups (done 17 Dec 2026)

Requirements: ALRT-08 (Web Push), DASH-04 (wall display), NFR-05 (retention job), NFR-06 (backups), deployment package.

- **Scheduler.** `app/services/jobs.py`: `tick` (the time-based alert rules for everyone, every 5 minutes) and `nightly` (close
  yesterday, finalise scores, run the AI suggestion rules, delete data older than the retention setting: posture events, audit
  log, read notifications). Three ways to run them: inside the API process (`SCHEDULER_ENABLED=true`, the VPS; a night already
  in the audit log is never repeated), Vercel Cron (`/api/v1/system/cron/nightly`, added to `vercel.json`, needs `CRON_SECRET`),
  or by hand (`POST /api/v1/system/run/{tick|nightly}`, Super Admin). Each run is in the audit log.
- **Web Push (ALRT-08).** Subscriptions per browser (`push_subscriptions`, migration 0014), `GET /push/public-key`,
  `POST /push/subscribe`, `POST /push/unsubscribe`. Every alert is pushed to its recipients after it is saved; a dead subscription
  is removed and a failing push never stops the alert. Needs the VAPID pair (`scripts/make_vapid_keys.py`); without it the
  Alerts page keeps the older "pop-up while the tab is open" option. The service worker (`web/sw.js`) shows the pop-up and opens
  the alert on click. Turn on in the Alerts page.
- **Wall display** (`/wall`, menu "Wall display"). Full screen, no menu: counts of Working, Idle, Inactive, Absent and On leave,
  the average score, then a rotating panel (top performers, who needs attention, open alerts). Refreshes every 10 seconds.
- **Deployment** (`infra/vps/`): `docker-compose.prod.yml` (PostgreSQL, API, Caddy with automatic HTTPS, nightly backup, optional
  AI), `Caddyfile`, `Dockerfile.web`, `.env.prod.example`, and the step-by-step guide `docs/DEPLOYMENT.md`.
- **Backups** (`infra/vps/backup.sh`, `restore.sh`): a compressed `pg_dump` every night at 02:00, 7 days kept, and a restore script.
  CI runs seed, backup, wipe, restore and compares the counts on PostgreSQL on every push.

Not verified: a real install on a VPS (none exists yet), and a push arriving on a real phone or Chrome. Both are done at the
final test with the client's server. Video relay (TURN) was built in 3.4 and is set in `.env.prod`.
