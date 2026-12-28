# DEMPO administrator guide

For the Super Admin and whoever runs the server. Installing and updating the server, backups and restore are in `DEPLOYMENT.md`.
Everyday use is in `USER-MANUAL.md`.

## 1. First setup (Settings > Setup)

The very first Super Admin is created on the server (`DEPLOYMENT.md`, step 6). After that, the Setup tab shows six steps: company profile, branches,
departments, shifts, holidays and employees. This is the full order, including what the checklist does not track:

1. **Company** — name, contact details and logo (Settings > Company, Branding).
2. **Branches** — add each branch: name, code, city, working days (Lahore: Monday to Saturday), hours, and the **office network**
   (public IP or range; check-in from outside it can be refused). Choose how people check in: **button**, **face or button**, or **face** only.
3. **Departments, shifts, holidays** (Shifts & holidays): a shift has a start, an end and **grace minutes**; late = check-in after start + grace.
4. **Users** (Accounts & access): create the managers and HR. DEMPO shows a temporary password once (or you type one): give it to the person yourself. An activation link (24 hours, works once, only for that email address) is e-mailed; the person sets their own password and connects Google Authenticator, and every later sign-in asks for a code. If email is not connected yet, see 6.
5. **Employees**: add one by one or **Import** a CSV or Excel file (use the template; nothing is saved while a row has an error). Then create each person's login in
   Accounts & access with the **same email**, which links the account to the employee.
6. **Cameras** (Cameras): see 4.
7. Press **Mark setup as finished** at the end.

## 2. Users, roles and branch limits

Five roles: Super Admin (everything), HR Manager (all branches, people and attendance, no live monitoring), Branch Manager (own branch only),
Team Lead (only the people of the teams they lead; made under *Teams*, role given by a Super Admin), Employee (own data only). Every request is checked on the server, including the branch limit, so a manager can never read another
branch even by changing the address. Under *Accounts & access* a Super Admin can add roles and change what a role may do and can **deactivate** a user (refused at login,
records kept) and **reactivate** later. HR can create Employee accounts only. **Keep at least two Super Admins.**

Passwords: 8+ characters with upper case, lower case and a number; stored with Argon2; 5 wrong attempts lock the account for 15 minutes.
Sessions: 15-minute access token, refreshed for 7 days (30 with Remember me).

## 3. Settings tabs

| Tab | What it controls |
|---|---|
| **Setup** | The checklist above. |
| **Company** | Company name, legal name, contact email, phone, website and head office address. It also has the *Break games* switch: turn it off and the Games page says games are switched off and no scores are saved. |
| **Branding** | Logo (PNG, JPG or WebP, up to 200 KB) and brand colour, shown on the sign-in page. |
| **Scoring** | Weights of the daily score (attendance, posture, activity, tasks; must total 100), the bands, the low-performer line and the goal, valid **from a date you choose**. Older scores change only when you press *Work out again* (up to 3 months). |
| **Camera rules** | **Threshold profiles**: the limits the cameras use to judge posture and activity, per position or department. One position can be in only one profile. |
| **Alerts** | When alerts fire: inactivity (standard 15 minutes), bad posture (10 minutes), score drop (15 points below the 7-day average), overwork (60 minutes after the shift), the repeat limit (30 minutes), and whether **critical alerts are also emailed**. Single alert types cannot be switched off. |
| **Other systems** (webhooks) | Send alerts to another system (chat, ticketing). Add an https address and choose events; each call is signed (see 7). |
| **Data & privacy** | **Retention** in days (default 365): posture events, activity history entries and read notifications older than this are deleted by the nightly job; daily totals stay. Also the **monitoring notice** text, which each person accepts once, at the first sign-in. Changing the text does **not** ask people who already accepted it. Have a lawyer read it before launch. |

## 4. Cameras and the AI service

1. *Cameras > Add*: name, branch, the stream address (RTSP, for example `rtsp://user:pass@192.168.1.20/stream1`), frame interval.
2. Draw the areas: **seat** (one employee; who it is comes from the seat), **entry / exit** (counts people at a door) and **restricted area** (raises an alert).
3. On a computer that can reach the cameras run the AI service: `python -m dempo_ai.run` (see `ai/README.md`; the Docker profile `ai` does the
   same). It reads each active camera, analyses posture and activity locally and sends only numbers (never video) to the API with the service token (`AI_SERVICE_TOKEN` on the server, `SERVICE_TOKEN` for the AI service; the same value).
4. *Cameras* shows each camera's health (online, offline since, last frame). An offline camera raises an alert.
5. **Check a real camera first:** on the AI computer run `python -m dempo_ai.check` (it tests the server, token, camera address, picture quality, people and seats and tells you what to fix). The whole real-camera procedure is in `docs/CAMERA-TEST-SHEET.md`.
6. `BACKEND_URL` is the API address and ends with `/api/v1`. When DEMPO runs in the cloud, the server cannot reach an office camera: the *Connection test* button then says so and does not mark the camera offline; the AI program in the office turns it Online. To draw areas on an IP camera, press *Get picture from camera* in the area editor: the AI program sends one still picture (kept 24 hours, deletable).

A laptop without a graphics card needs about 0.8 s per camera picture, so plan one camera at one picture per second on it (two cameras at one picture every two seconds); test with the real cameras at handover.
Put each camera close to the desks: on a wide office view 29 of 31 near people were found but only 7 of 20 in the far rows (`docs/AI-MEASUREMENT-ROUND-3.md`). Measured accuracy (AI rounds 1 and 2, public clips) is in `docs/AI-MEASUREMENT-ROUND-2.md`;
posture 75% and movement 50% were below the 80% target, so treat the AI score as a helper and keep human review on. A later test of working / idle on new clips was right only 3 times in 6 and 6 times in 9 (`docs/AI-MEASUREMENT-ROUND-4.md`): until it is proven, consider a lower *Active time* weight in Settings > Scoring. **My webcam** is an alternative
for people at a computer.

Live screen and webcam viewing between browsers needs a relay on most networks: set the Cloudflare TURN key (or your own TURN server) in the server settings (`.env.prod`).

## 4b. The help assistant (Settings by environment, no screen)

Every user has the headset icon (top bar): text and voice help, answers from `USER-MANUAL.md` and this guide (the admin guide is only used for HR and the Super Admin), and confirmed actions (open a page, send a leave request, check in or out, mark notifications read).

- **Free smart mode (testing):** create a free key at Google AI Studio (aistudio.google.com, no card) and set `GEMINI_API_KEY` on the server, then redeploy. Optional `ASSISTANT_GEMINI_MODEL` (default `gemini-flash-latest`). The free tier has daily limits and Google may use free-tier text to improve its products, so use it with demo data only; for real staff use a paid key. `ASSISTANT_PROVIDER` can force `claude`, `gemini` or `guide` (default `auto`: Claude if its key is set, else Gemini, else the built-in guide).
- **Check how accurate the assistant is:** in `backend/`, `python -m app.assistant.evaluate` tests the built-in guide on a list of real questions; add `--model` (with a key set) to test Claude or Gemini. Each question is one request to the model.
- **Smart mode (paid):** set `ANTHROPIC_API_KEY` on the server (Vercel: project settings, Environment Variables, then redeploy). Optional: `ASSISTANT_MODEL` (default `claude-sonnet-5-5`) and `ASSISTANT_PER_HOUR` (default 30 questions per person per hour; it keeps the bill predictable). Each answer is billed by Anthropic per use. Without a key, or if the AI service cannot be reached, the built-in guide answers (English only), so the feature never breaks.
- **What leaves the server:** the question, the last few chat lines, the person's role name, the page they are on, today's date, the pages they may open, and the matching manual excerpts. No names, emails, salaries or records. Questions are not stored; the activity history shows only "assistant_question" with the mode.
- **Keeping it correct:** the assistant's knowledge is a copy of `docs/USER-MANUAL.md` and `docs/ADMIN-GUIDE.md` in `backend/app/assistant/kb/`, plus one guide file per page in `backend/app/assistant/kb/guide/` (what the page is for and what each role does there). A test checks that every page has a guide with all four roles. When a page changes, update its guide file. After changing either manual, copy it there again (a test fails until you do). New pages must be added to `backend/app/assistant/screens.py`.
- **Voice** uses the browser's own speech features. Chrome and Edge send the audio to their speech service; it is not sent to DEMPO. The microphone needs HTTPS (the staging and live sites have it).

## 5. Alerts, suggestions and the nightly job

- Alerts come from rules (inactivity, posture, score drop, camera offline, restricted area, lateness, overwork). The same alert is not repeated inside the repeat limit.
  A manager *acknowledges* an alert; that is recorded.
- **Push**: set the VAPID keys on the server (`python backend/scripts/make_vapid_keys.py`, keep the private key secret). Users switch it on themselves in Alerts.
- **Email**: set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`. For Gmail use `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, your address as `SMTP_USER` and `SMTP_FROM`, a Google **app password** as `SMTP_PASSWORD`, and `APP_BASE_URL` (the app address). Until then emails (activation, reset, critical alerts) are only written to the log.
- **Scheduler**: every 5 minutes the time-based alert rules; every night (after 00:10) close the day (Absent, automatic check-out), finalise scores, run the AI suggestion
  rules and the retention clean-up. Look for `job_tick` and `job_nightly` in the Activity history. A failed run shows `*_failed` with the reason. Super Admin can run one by hand:
  `POST /api/v1/system/run/nightly`. On Vercel staging the same jobs run from cron and need `CRON_SECRET`.
- **Suggestions**: 11 written rules with evidence; each can be accepted, dismissed or finished. They are advice, never automatic actions.

## 6. Reports and exports

Reports (Performance, Employee, Attendance, Tasks, Posture, Posture log, Branch comparison) export to PDF, Excel and CSV. Managers get their branch; HR and the Super Admin get all.
Employee exports show one person only. Exports for 500 employees have not been timed yet; narrow the dates if one feels slow.

### The weekly summary e-mail
- Turn it on in **Settings**, with the switch **E-mail managers last week's summary**. It is off until you do.
- It is sent by the nightly job on Monday, shortly after midnight office time, once per week, to every active user who may view reports. Each gets
  only the people they look after. E-mail must be set up (`SMTP_HOST` and the related variables).
- Test it with **Reports > E-mail me the weekly summary**.

## 7. Other systems (webhooks)

Each call is a JSON POST: `{"event", "sent_at", "data"}` with headers `X-DEMPO-Event` and `X-DEMPO-Signature: sha256=<hex>`. The signature is HMAC-SHA-256 of the raw body with the webhook secret
shown once when you create it. Verify it before trusting a call. Only https addresses on public servers are accepted. The last status of each call is shown next to the webhook; a failed call is not retried, so make your receiver reliable.

## 8. Security checklist for go-live

- Strong, unique `SECRET_KEY`, `ENCRYPTION_KEY` (back it up: without it CNIC numbers cannot be read), `POSTGRES_PASSWORD`, `CRON_SECRET`, `AI_SERVICE_TOKEN`.
- HTTPS only (Caddy does this); ports 80 and 443 open, the database port closed.
- Demo data and demo sign-in buttons **off** (`SEED_DEMO_DATA=false`; build the app with `--dart-define=SHOW_DEMO_ACCOUNTS=false`).
- At least two Super Admins; deactivate leavers the same day.
- Test the backup restore once at handover (see `DEPLOYMENT.md`) and copy backups off the server weekly.
- Review the Activity history monthly. Retention for audit and posture data is set in Settings > Data & privacy.
- Run `tools/security_sweep.py` against the new server after each update (it needs the demo data, so run it on a copy).

## 9. Health, status and troubleshooting

- **Settings > System status** (Super Admin): database, whether the five-minute and nightly jobs ran, which services are on (email, push, AI service, error tracking) and the latest errors. People who hit a server error see a code (8 characters); find the same code in this list and in the server log.
- **Uptime:** point any uptime monitor (UptimeRobot, Better Stack and similar) at `https://your-domain/health`. It answers 503 when the database is down, so the monitor raises the alarm.
- **Error tracking (optional):** set `SENTRY_DSN` and errors are also sent to Sentry. Leave it empty to keep everything on your own server.
- **Two-step sign-in** is offered to every user (My profile). A Super Admin or HR who loses their phone is reset by another admin (*Users > Turn off two-step sign-in*).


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
| Scores empty | The nightly job (Activity history) or *Work out again* in Settings > Scoring. |
| Slow with many users | See the load test in `PHASE-5.md`; the server needs about 4 vCPU and 8 GB RAM for 100 users online. |
