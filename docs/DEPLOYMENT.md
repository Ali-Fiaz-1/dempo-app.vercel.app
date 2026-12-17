# DEMPO deployment guide (one Linux server with Docker)

For the client's server: Ubuntu 22.04 or 24.04, a public address, SSH access and a domain name whose DNS you can change
(requirements, Section 9). Recommended: 4 vCPU, 8 GB RAM, 80 GB disk for 5 branches, 500 employees and 100 users online.
The AI service with cameras needs more CPU (see the sizing note in the requirements).

## What runs

| Container | What it does |
|---|---|
| `db` | PostgreSQL 16, data in the `pgdata` volume |
| `backend` | the API; also runs the scheduler (every 5 minutes and nightly) |
| `web` | Caddy: serves the app, gets and renews the HTTPS certificate, passes `/api` to the backend |
| `backup` | a database backup every night at 02:00, keeps 7 days (NFR-06) |
| `ai` | camera analysis; optional (`--profile ai`) |

## First install

1. Point the domain's DNS `A` record at the server. Open ports 80 and 443; keep every other port except SSH closed.
2. Install Docker: `curl -fsSL https://get.docker.com | sh`, then clone the repository.
3. Build the app on a machine with Flutter, **without the demo sign-in buttons**, and copy `app/build/web` to the same place on the server:
   `cd app && flutter build web --release --dart-define=SHOW_DEMO_ACCOUNTS=false`
4. `cd infra/vps && cp env.prod.example .env.prod`, then fill in `.env.prod`: domain, `POSTGRES_PASSWORD` (letters and digits only), `SECRET_KEY`,
   `ENCRYPTION_KEY`, `AI_SERVICE_TOKEN`, the VAPID keys (`python backend/scripts/make_vapid_keys.py`), SMTP when you have it.
   Keep a copy of `.env.prod` in a safe place off the server: without `ENCRYPTION_KEY` the CNIC numbers in a backup cannot be read.
5. Start: `sh dempo.sh up -d --build`. The database tables are created by themselves. (`dempo.sh` is `docker compose` with the right files.)
6. Create the first Super Admin. It asks for the password:
   `sh dempo.sh exec backend python -m app.create_admin --email you@company.com --name "Your Name"`
7. Open `https://your-domain`, sign in, and follow Settings > Setup (`ADMIN-GUIDE.md`). Check `https://your-domain/health`.

Never run `python -m app.seed` on the real system: it adds demo people with a known password.

## Updating

Make a backup (below), `git pull`, build the app again (step 3), then `sh dempo.sh up -d --build`. Database changes run when the backend starts.

## Backups and restore (NFR-06)

A backup is made every night at 02:00 UTC (07:00 in Pakistan), and the newest 7 days are kept. Documents, task files and face codes are stored in
the database, so one backup file holds everything except `.env.prod`. Run these in `infra/vps`:

- Make one now: `sh dempo.sh exec backup sh /backup.sh`
- List them: `sh dempo.sh exec backup ls -l /backups`
- Copy one off the server (do this weekly; the backups are on the same disk as the database): `sh dempo.sh cp backup:/backups/<file> .`
- Restore (replaces everything in the database):
  1. `sh dempo.sh stop backend`
  2. `sh dempo.sh exec backup sh /restore.sh /backups/<file>` and answer `yes`
  3. `sh dempo.sh start backend`

## Scheduled jobs

Inside the backend (`SCHEDULER_ENABLED=true`): the time-based alert rules every 5 minutes, and after 00:10 every night: close the
day (Absent and automatic check-out), finalise scores, run the AI suggestion rules and delete data older than the retention
setting (default 12 months). Each run is in the audit log (`job_tick`, `job_nightly`); a Super Admin can run one by hand with
`POST /api/v1/system/run/nightly`.

## Web Push

Set `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` and `VAPID_SUBJECT`. Users turn push on in the Alerts page. It needs HTTPS. On iPhone
and iPad it works only after "Add to Home Screen".

## Wall display

Open `https://your-domain/wall` on the office TV, signed in with a manager or Super Admin account (*Wall display* in the
menu). Press F11 for full screen. The page refreshes every 10 seconds.

## Operations

- Health: `/health` (backend and database; answers 503 when the database is down: use it for an uptime monitor). Status page: Settings > System status. Optional `SENTRY_DSN` sends errors to Sentry. Logs: `sh dempo.sh logs -f backend`.
- Restart: `sh dempo.sh restart backend`.
- Status of containers: `sh dempo.sh ps`.

## What is tested and what is not

On every push GitHub Actions (job *Server package (Docker)*) starts this whole stack on a clean Ubuntu machine: database, API, HTTPS and app, first Super
Admin, sign-in, backup, data loss, restore, sign-in again. Not covered there: a real domain with its public certificate, the AI container with real cameras,
email, push on a phone, and speed on the real server. Check these at the first install.
