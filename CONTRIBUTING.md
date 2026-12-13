# Team workflow

## Members and ownership

| Member | Owns | Branch prefix |
|---|---|---|
| A – Hamza Rasheed | Flutter app and PWA (`app/`), repository settings | `a/` |
| B – M. Fareed | AI vision service and cameras (`ai/`), camera and live-monitoring screens | `b/` |
| C – M. Umair Nadeem | Backend, database and deployment (`backend/`, `infra/`) | `c/` |

## Rules

1. **Commit from your own GitHub account.** The teachers check contributions per member.
2. `main` is protected. Never push to it directly.
3. Create a branch for each piece of work: `a/login-screen`, `b/yolo-pose`, `c/branches-api`.
4. Open a pull request into `main`. One other member reviews it, and CI must pass.
5. Write clear commit messages: `feat(auth): lock account after 5 failed logins`,
   `fix(employees): validate CNIC`, `docs: update README`.
6. **Push at least every Sunday** (20 Dec, 27 Dec, 3 Jan) and on every phase deadline.
7. Never commit passwords, API keys or `.env` files. Use `.env.example` for settings.
8. Large files (videos, model weights) stay out of git.

## Phase tags

Each phase ends with a tag and a GitHub Release that lists what A, B and C completed.

| Tag | Date |
|---|---|
| `phase-1` | Tue 15 Dec 2026 |
| `phase-2` | Thu 31 Dec 2026 |
| `phase-3` | Fri 8 Jan 2027 (feature freeze) |
| `v1.0-rc` | Fri 15 Jan 2027 |
| `v1.0` | Mon 18 Jan 2027 |

## Before opening a pull request

- Backend: `cd backend && ruff check app tests && pytest`
- App: `cd app && flutter analyze && flutter test`
- AI: `cd ai && pytest`
