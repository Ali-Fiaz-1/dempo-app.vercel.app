# DEMPO – Digital Employee Management & Performance Optimization

An employee management and performance system for companies with several branches. Office cameras and AI measure
attendance, activity and sitting posture, and every employee gets a daily efficiency score from 0 to 100.
It is one web app that installs as a PWA on Windows, macOS, Linux, Android and iPhone/iPad.

| Part | Folder | Technology |
|---|---|---|
| App (PWA) | [`app/`](app/) | Flutter Web (Dart) |
| AI vision service | [`ai/`](ai/) | Python, YOLOv8-Pose, OpenCV |
| Backend API | [`backend/`](backend/) | Python, FastAPI, SQLAlchemy, Alembic |
| Database | – | PostgreSQL (Neon on staging) |
| Server package | [`infra/vps`](infra/vps), [`docker-compose.yml`](docker-compose.yml) | Docker, Caddy |

## Live test site

| What | Address |
|---|---|
| Web app | https://dempo-app.vercel.app |
| API and its docs | https://dempo-api-staging.vercel.app · `/docs` |

A commit on `main` redeploys the API (`backend/` changes) or the web app (`app/` changes). Database migrations are not run
by Vercel: run `alembic upgrade head` on the staging database before pushing a change that needs one.

## Run locally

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

API docs: http://localhost:8000/docs. Docker option: `docker compose up --build`.
The web app: `cd app && flutter run -d chrome --dart-define=API_BASE_URL=http://localhost:8000/api/v1`.

## Demo accounts (dummy data)

The password is `SEED_PASSWORD` in [`backend/.env.example`](backend/.env.example). The sign-in page also has one-click demo buttons.

| Email | Role |
|---|---|
| admin@dempo.test | Super Admin |
| hr@dempo.test | HR Manager |
| manager.lahore@dempo.test, manager.karachi@dempo.test, manager.islamabad@dempo.test | Branch Manager |
| employee@dempo.test | Employee |

## Checks before every push

```bash
cd backend && ruff check app tests alembic && pytest
cd app && flutter analyze && flutter test
cd ai && ruff check . && pytest
```

## Documents

| File | For |
|---|---|
| [`docs/USER-MANUAL.md`](docs/USER-MANUAL.md) | Employees, managers and HR |
| [`docs/ADMIN-GUIDE.md`](docs/ADMIN-GUIDE.md) | Super Admin |
| [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md) | Installing on an office server |
| [`docs/DEMPO-FINAL-TEST-AND-FEATURES.md`](docs/DEMPO-FINAL-TEST-AND-FEATURES.md) | Every feature and a test list per role |
| [`docs/PHASE-5.md`](docs/PHASE-5.md) | Security check, load test and acceptance results |
| [`docs/CAMERA-TEST-SHEET.md`](docs/CAMERA-TEST-SHEET.md) | Testing the real cameras |
| [`docs/TRACEABILITY.md`](docs/TRACEABILITY.md) | Requirement to test map |
| [`docs/AI-MEASUREMENT-ROUND-1.md`](docs/AI-MEASUREMENT-ROUND-1.md), [`ROUND-2`](docs/AI-MEASUREMENT-ROUND-2.md) | AI accuracy results |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Team GitHub workflow |
