# DEMPO administrator guide

For the Super Admin and whoever runs the server. Installing and updating the server, backups and restore are in `DEPLOYMENT.md`.
Everyday use is in `USER-MANUAL.md`.

## 1. First setup (Settings > Setup)

The Setup tab is a checklist. Work through it in order; each line turns green when done:

1. **Company** — name, contact details and logo (Settings > Company, Branding).
2. **Branches** — add each branch: name, code, city, working days (Lahore: Monday to Saturday), hours, and the **office network**
   (public IP or range; check-in from outside it can be refused). Choose the **face mode** (face check-in off, optional or required).
3. **Departments, shifts, holidays** (Shifts & holidays): a shift has a start, an end and **grace minutes**; late = check-in after start + grace.
4. **Users** (Users & roles): create the managers and HR. A set-password email goes out; if email is not connected yet, see 6.
5. **Employees**: add one by one or **Import** a CSV (use the template; rejected rows are listed with the reason). Then create each employee's login.
6. **Cameras** (Cameras): see 4.
7. Press **Complete setup** at the end.

## 2. Users, roles and branch limits

Four roles: Super Admin (everything), HR Manager (all branches, people and attendance, no live monitoring), Branch Manager (own branch only),
Employee (own data only). Every request is checked on the server, including the branch limit, so a manager can never read another
branch even by changing the address. Under *Users & roles* a Super Admin can change what a role may do and can **deactivate** a user (refused at login,
records kept) and **reactivate** later. HR can create Employee accounts only. **Keep at least two Super Admins.**

Passwords: 8+ characters with upper, lower, number, symbol; stored with Argon2; 5 wrong attempts lock the account for 15 minutes.
Sessions: 15-minute access token, refreshed for 7 days (30 with Remember me).

## 3. Settings tabs

| Tab | What it controls |
|---|---|
| **Setup** | The checklist above. |
| **Company** | Name, contact details, and the **monitoring notice** text every user must accept (also re-shown when you change it). |
| **Branding** | Logo and colours shown on the login screen and reports. |
| **Scoring** | Weights of the daily score (attendance, posture, activity, tasks; must total 100), the bands, the low-performer line, and *Recalculate* for a period after a change. |
| **AI profiles** | **Threshold profiles**: per position or department, how long bad posture or idleness must last before it counts. One position can be in only one profile. |
| **Alerts** | Which alert types are on, their limits (inactivity minutes, posture minutes, score-drop %, overwork minutes after shift end), who is told, and whether **critical alerts are also emailed**. |
| **Webhooks** | Send alerts to another system (chat, ticketing). Add an https address and choose events; each call is signed (see 7). |
| **Data & privacy** | **Retention** in days (default 365): posture events, audit log entries and read notifications older than this are deleted by the nightly job. Privacy rules. |

## 4. Cameras and the AI service

1. *Cameras > Add*: name, branch, the stream address (RTSP, for example `rtsp://user:pass@192.168.1.20/stream1`), frame interval.
2. Draw the **seat zones** (who sits where; identity of a person at a seat comes from the seat) and any **restricted zone**.
3. On a computer in the same network (or the server) run the AI service: `python -m dempo_ai.run` (see `ai/README.md`; the Docker profile `ai` does the
   same). It reads each active camera, analyses posture and activity locally and sends only numbers (never video) to the API with `AI_SERVICE_TOKEN`.
4. *Cameras* shows each camera's health (online, offline since, last frame). An offline camera raises an alert.

CPU sizing is not measured yet for many cameras: test with the real cameras at handover and size the AI computer from that. Measured accuracy (AI rounds 1 and 2, public clips) is in `docs/AI-MEASUREMENT-ROUND-2.md`;
posture 75% and movement 50% were below the 85% target, so treat the AI score as a helper and keep human review on. **Webcam mode** is an alternative
for people at a computer.

Live screen and webcam viewing between browsers needs a relay on most networks: set the Cloudflare TURN key (or your own TURN server) in the server settings (`.env.prod`).

## 5. Alerts, suggestions and the nightly job

- Alerts come from rules (inactivity, posture, score drop, camera offline, restricted zone, lateness, overwork). The same alert is not repeated within its cool-down.
  A manager *acknowledges* an alert; that is recorded.
- **Push**: set the VAPID keys on the server (`python backend/scripts/make_vapid_keys.py`, keep the private key secret). Users switch it on themselves in Alerts.
- **Email**: set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`. Until then emails (set-password, reset, critical alerts) are only written to the log.
- **Scheduler**: every 5 minutes the time-based alert rules; every night (after 00:10) close the day (Absent, automatic check-out), finalise scores, run the AI suggestion
  rules and the retention clean-up. Look for `job_tick` and `job_nightly` in the Audit log. A failed run shows `*_failed` with the reason. Super Admin can run one by hand:
  `POST /api/v1/system/run/nightly`. On Vercel staging the same jobs run from cron and need `CRON_SECRET`.
- **AI suggestions**: 11 written rules with evidence; each can be accepted, dismissed or finished. They are advice, never automatic actions.

## 6. Reports and exports

Reports (Performance, Employee, Attendance, Tasks, Posture, Posture log, Branch comparison) export to PDF, Excel and CSV. Managers get their branch; HR and the Super Admin get all.
Employee exports show one person only. Very large exports (500 employees over a long period) can take some seconds; narrow the dates if it feels slow.

## 7. Webhooks

Each call is a JSON POST: `{"event", "sent_at", "data"}` with headers `X-DEMPO-Event` and `X-DEMPO-Signature: sha256=<hex>`. The signature is HMAC-SHA-256 of the raw body with the webhook secret
shown once when you create it. Verify it before trusting a call. Only https addresses on public servers are accepted. The last status of each call is shown next to the webhook; a failed call is not retried, so make your receiver reliable.

## 8. Security checklist for go-live

- Strong, unique `SECRET_KEY`, `ENCRYPTION_KEY` (back it up: without it CNIC numbers cannot be read), `POSTGRES_PASSWORD`, `CRON_SECRET`, `AI_SERVICE_TOKEN`.
- HTTPS only (Caddy does this); ports 80 and 443 open, the database port closed.
- Demo data and demo sign-in buttons **off** (`SEED_DEMO_DATA=false`; build the app with `--dart-define=SHOW_DEMO_ACCOUNTS=false`).
- At least two Super Admins; deactivate leavers the same day.
- Test the backup restore once at handover (see `DEPLOYMENT.md`) and copy backups off the server weekly.
- Review the Audit log monthly. Retention for audit and posture data is set in Settings > Data & privacy.
- Run `tools/security_sweep.py` against the new server after each update (it needs the demo data, so run it on a copy).

## 9. Health and troubleshooting

| Problem | Check |
|---|---|
| App will not load | `https://your-domain/health` should say ok; `docker compose ps`; `docker compose logs backend`. |
| Everyone gets errors after an update | Backend logs; usually a missing setting or a failed migration. Restore the last backup if needed. |
| Check-in refused from home | The branch's office network and face mode (Branches). |
| Face check-in fails | Light and distance first; then HR resets the face. Tell your developer the on-screen message. |
| Live view stays on "connecting" | TURN relay not set, or a company firewall blocks it. |
| Camera shows offline | The stream address and network; is `dempo_ai.run` running? |
| No push | VAPID keys set? Browser allowed notifications? On iPhone it needs *Add to Home Screen*. |
| No emails | SMTP values; the logs show each attempt. |
| Scores empty | The nightly job (Audit log) or *Recalculate* in Settings > Scoring. |
| Slow with many users | See the load test in `PHASE-5.md`; the server needs about 4 vCPU and 8 GB RAM for 100 users online. |
