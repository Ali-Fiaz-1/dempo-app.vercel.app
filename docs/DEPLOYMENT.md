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

1. Point the domain's DNS `A` record at the server. Open ports 80 and 443.
2. Install Docker: `curl -fsSL https://get.docker.com | sh`, then clone the repository.
3. Build the app on any machine with Flutter, or take the artifact from GitHub Actions:
   `cd app && flutter build web --release` (copy `app/build/web` to the server's `app/build/web`).
4. `cd infra/vps && cp .env.prod.example .env.prod` and fill in the values (domain, a long database password, `SECRET_KEY`,
   `ENCRYPTION_KEY`, `AI_SERVICE_TOKEN`, the VAPID keys from `python backend/scripts/make_vapid_keys.py`, SMTP when you have it).
   Keep `ENCRYPTION_KEY` safe: without it the encrypted CNIC numbers cannot be read.
5. `docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build`
6. Open `https://your-domain`. The database is migrated on start. The first Super Admin is created with
   `docker compose -f docker-compose.prod.yml exec backend python -m app.seed` only for a demo system; for a real system create
   the first Super Admin from the command line (see the API guide) and set `SEED_DEMO_DATA=false` (the default here).
7. Check `https://your-domain/health` (shows `ok`) and Settings > the setup checklist.

## Updating

`git pull`, rebuild the app (step 3), then `docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build`.
Migrations run by themselves when the backend starts. Take a backup first (below).

## Backups and restore (NFR-06)

Backups are `*.sql.gz` files in the `backups` volume, one per night, the newest 7 kept.

- Make one now: `docker compose -f docker-compose.prod.yml exec backup sh /backup.sh`
- List them: `docker compose -f docker-compose.prod.yml exec backup ls -l /backups`
- Copy one off the server: `docker compose -f docker-compose.prod.yml cp backup:/backups/<file> .` (do this weekly)
- Restore (replaces everything in the database):
  1. `docker compose -f docker-compose.prod.yml stop backend`
  2. `docker compose -f docker-compose.prod.yml run --rm -v $PWD/restore.sh:/restore.sh:ro -v dempo_backups:/backups backup sh /restore.sh /backups/<file>`
  3. `docker compose -f docker-compose.prod.yml start backend`

The restore procedure is exercised on every push to GitHub (CI job "Backups and restore on PostgreSQL": seed, backup, wipe,
restore, compare counts). The restore on the client's own server is done once at handover and written in the test report.
Uploaded files (`uploads` volume) are not in the database backup: copy that volume too (`docker run --rm -v dempo_uploads:/d -v $PWD:/b alpine tar czf /b/uploads.tgz -C /d .`).

## Scheduled jobs

Inside the backend (`SCHEDULER_ENABLED=true`): the time-based alert rules every 5 minutes, and after 00:10 every night: close the
day (Absent and automatic check-out), finalise scores, run the AI suggestion rules and delete data older than the retention
setting (default 12 months). Each run is in the audit log (`job_tick`, `job_nightly`); a Super Admin can run one by hand with
`POST /api/v1/system/run/nightly`.

## Web Push

Set `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY` and `VAPID_SUBJECT`. Users turn push on in the Alerts page. It needs HTTPS. On iPhone
and iPad it works only after "Add to Home Screen".

## Wall display

Open `https://your-domain/wall` on the office TV, signed in with a manager or Super Admin account (Alerts > Wall display in the
menu). Press F11 for full screen. The page refreshes every 10 seconds.

## Operations

- Health: `/health` (backend and database). Logs: `docker compose -f docker-compose.prod.yml logs -f backend`.
- Restart: `docker compose -f docker-compose.prod.yml restart backend`.
- Status of containers: `docker compose -f docker-compose.prod.yml ps`.

Not verified yet: a full install on a real server (the files here were checked by reading and by the CI backup test, not run on
a VPS because none is available yet). Do the first install together with the client and note any change in this guide.
