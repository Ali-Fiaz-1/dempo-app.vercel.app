"""DEMPO API entry point. Run locally with: uvicorn app.main:app --reload"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.routes import (
    alerts,
    announcements,
    assistant,
    attendance,
    auth,
    branches,
    calendar,
    camera_live,
    cameras,
    chat,
    corrections,
    departments,
    documents,
    employee_import,
    employees,
    face,
    games,
    holidays,
    leave,
    live,
    meetings,
    misc,
    notifications,
    photos,
    posture,
    push,
    recognition,
    reports,
    roles,
    roster,
    scores,
    shifts,
    suggestions,
    system,
    tasks,
    teams,
    threshold_profiles,
    users,
    view_sessions,
    wallet,
)
from app.api.routes import settings as settings_routes
from app.core import monitor, scheduler
from app.core.config import settings
from app.core.database import SessionLocal

monitor.init_sentry()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    stop = scheduler.start() if settings.scheduler_enabled else None
    yield
    if stop is not None:
        stop.set()


app = FastAPI(
    lifespan=lifespan,
    title=settings.app_name,
    version="0.1.1",
    description="Digital Employee Management & Performance Optimization – backend API.",
    docs_url="/docs",
    redoc_url="/redoc",
)

@app.middleware("http")
async def security_headers(request, call_next):
    """NFR-04: standard browser protections on every API answer."""
    try:
        response = await call_next(request)
    except Exception as exc:  # noqa: BLE001 - any unhandled error becomes a clean answer with an id the user can quote
        error_id = monitor.record_error(request.url.path, request.method, exc)
        response = JSONResponse(
            {"detail": f"Something went wrong on our side. If it keeps happening, tell the administrator this code: {error_id}", "error_id": error_id},
            status_code=500,
        )
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Cache-Control", "no-store") if request.url.path.startswith("/api/") else None
    if settings.environment != "local":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    # The Flutter dev server picks a random localhost port, so allow localhost on any port.
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (
    auth.router, users.router, roles.router, settings_routes.router, branches.router, departments.router, employee_import.router, employees.router,
    face.router, shifts.router, holidays.router, camera_live.router, cameras.router, attendance.router, corrections.router, leave.router, documents.router,
    posture.router, roster.router, wallet.router, chat.router, games.router, assistant.router,
    tasks.router, announcements.router, notifications.router, live.router, view_sessions.router, threshold_profiles.router,
    teams.router, meetings.router, calendar.router, recognition.router,
    scores.router, alerts.router, reports.router, suggestions.router, push.router, photos.router,
    system.router, misc.router,
):
    app.include_router(router, prefix=settings.api_prefix)


@app.get("/health", tags=["System"], summary="Health check (NFR-08)")
def health() -> dict:
    database = "ok"
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001 - report any database failure as unhealthy
        database = "error"
    body = {"status": "ok" if database == "ok" else "degraded", "service": "backend", "database": database, "version": app.version}
    # 503 when the database is down, so an uptime monitor raises the alarm
    return JSONResponse(body, status_code=200 if database == "ok" else 503)
