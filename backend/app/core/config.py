"""Application settings, read from environment variables or a .env file."""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "DEMPO API"
    environment: str = "local"  # local | staging | production
    api_prefix: str = "/api/v1"

    # Security. Override SECRET_KEY and ENCRYPTION_KEY outside local development.
    secret_key: str = "local-dev-only-secret-key-change-me-0123456789abcdef"
    encryption_key: str | None = None  # Fernet key for CNIC; derived from SECRET_KEY if empty
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 15  # AUTH-02
    refresh_token_days: int = 7  # AUTH-02
    refresh_token_remember_days: int = 30  # AUTH-02 "Remember me"
    login_max_attempts: int = 5  # AUTH-03
    login_lock_minutes: int = 15  # AUTH-03

    # Storage
    database_url: str = "sqlite:///./dempo.db"
    redis_url: str = "redis://localhost:6379/0"

    # Email for account set-up and password reset (AUTH-01, AUTH-05). Without SMTP_HOST the emails are only
    # logged (development and staging); set the SMTP_* values to send real emails.
    sentry_dsn: str | None = None  # optional: send errors to Sentry (needs the sentry-sdk package)

    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "DEMPO <no-reply@dempo.local>"
    app_base_url: str = "http://localhost:5000"  # where the web app lives; used in email links
    set_password_hours: int = 48  # old-style set-password link (accounts made before activation links)
    activation_hours: int = 24  # how long a new account's activation link works
    reset_password_minutes: int = 30  # AUTH-05

    # AUTH-11: text shown on the first login. The final wording is supplied by the client.
    monitoring_notice_text: str = (
        "DEMPO uses office cameras to measure attendance, activity and sitting posture and to calculate your "
        "efficiency score. No video or images are stored. You can see your own data and the reasons behind your "
        "score. If your branch uses face check-in, a numeric face code (not a photo) is stored encrypted. "
        "By continuing you confirm that you have read this notice."
    )

    # Face matching (Part 3.1): two face codes closer than this are the same person (lower = stricter).
    face_match_threshold: float = 0.5

    # Attendance days are judged in this time zone (shift times are local times).
    timezone: str = "Asia/Karachi"

    # Secrets for machine callers. Leave empty to switch the endpoint off.
    # Help assistant: with a key the answers are written by Claude from the DEMPO manuals; without it the built-in guide answers.
    anthropic_api_key: str | None = None
    assistant_model: str = "claude-sonnet-5-5"
    # Free engine: a Google AI Studio key (no card). The free tier may let Google use the text to improve its products: demo data only.
    gemini_api_key: str | None = None
    notification_sync_seconds: int = 30  # how often the bell poll also creates due reminders
    assistant_gemini_model: str = "gemini-flash-latest"
    assistant_gemini_fallback_model: str = "gemini-flash-lite-latest"  # used when the first one is busy or over its limit
    assistant_provider: str = "auto"  # auto = Claude if its key is set, else Gemini if its key is set, else the built-in guide; or claude | gemini | guide
    assistant_per_hour: int = 30  # questions one person may ask per hour (keeps the bill predictable)
    ai_service_token: str | None = None  # the AI service sends posture events with this token (POST-06)
    cron_secret: str | None = None  # the scheduler (Vercel Cron) closes the day with this secret (ATND-10)
    scheduler_enabled: bool = False  # run the nightly and 5-minute jobs inside the API process (the VPS; Vercel uses its own cron)

    # Web Push (ALRT-08). Make the pair with `python scripts/make_vapid_keys.py`. Without them push stays off.
    vapid_public_key: str | None = None
    vapid_private_key: str | None = None
    vapid_subject: str = "mailto:admin@example.com"

    # Employee documents (EMPL-05)
    max_document_mb: int = 10
    max_documents_per_employee: int = 50

    # Tasks, reminders and the live status board (TASK-01, TASK-04, ALRT-09, DASH-04)
    max_task_attachments: int = 5
    max_chat_file_mb: int = 5  # one file per chat message
    task_reminder_hours: int = 24  # the assignee is reminded this long before the due time
    live_stale_seconds: int = 180  # an AI result older than this no longer counts as the live state

    # Cameras (CAMR-03, CAMR-07) and automatic attendance (ATND-02, ATND-05)
    camera_offline_seconds: int = 120  # no frames for this long: Offline
    camera_degraded_seconds: int = 120  # frame rate below half the setting for this long: Degraded
    media_relay_url: str | None = None  # live video relay (MediaMTX), e.g. https://relay.example.com; empty on staging
    simulated_video_base_url: str | None = None  # where demo videos can be played from in the browser
    auto_checkout_absent_minutes: int = 30  # ATND-02: absent this long ends the day's presence
    break_min_minutes: int = 5  # ATND-05: an absence of at least this long counts as a break

    # Live screen and webcam viewing (Part 3.4). STUN finds the way between two browsers; most real networks also need a
    # TURN relay: set CLOUDFLARE_TURN_* below, or a fixed TURN server (TURN_URLS may hold several comma-separated addresses).
    stun_urls: str = "stun:stun.l.google.com:19302"
    turn_urls: str | None = None
    turn_username: str | None = None
    turn_credential: str | None = None
    # Cloudflare TURN (Realtime > TURN Server > create a key): the key ID and its secret. The secret stays on the server.
    cloudflare_turn_key_id: str | None = None
    cloudflare_turn_key_token: str | None = None
    view_request_seconds: int = 60  # an unanswered request expires after this long
    view_lost_seconds: int = 45  # a live view with no sign of life from either side for this long is closed

    # CORS: comma-separated origins; localhost on any port is always allowed in local env.
    cors_origins: str = ""

    @field_validator("database_url")
    @classmethod
    def _use_psycopg_driver(cls, value: str) -> str:
        # Neon and Render give "postgres://" or "postgresql://" URLs; SQLAlchemy needs the psycopg driver name.
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix):]
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

# The demo accounts use the reserved ".test" domain. The email validator rejects reserved
# domains, so allow ".test" everywhere except production.
if settings.environment != "production":
    import email_validator

    if "test" in email_validator.SPECIAL_USE_DOMAIN_NAMES:
        email_validator.SPECIAL_USE_DOMAIN_NAMES.remove("test")
