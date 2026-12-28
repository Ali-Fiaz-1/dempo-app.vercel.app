import re

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.schemas.common import ORMModel, UtcDatetime

HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
LOGO_RE = re.compile(r"^data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+$")
MAX_LOGO_CHARS = 280_000  # about 200 KB of image


class Branding(BaseModel):
    """Shown before sign-in: login page and browser title."""

    company_name: str
    logo_data_url: str | None
    brand_color: str


class SettingsOut(ORMModel):
    company_name: str
    legal_name: str | None
    contact_email: str | None
    phone: str | None
    address: str | None
    website: str | None
    logo_data_url: str | None
    brand_color: str
    weight_attendance: int
    weight_active: int
    weight_posture: int
    weight_tasks: int
    alert_inactivity_minutes: int
    alert_bad_posture_minutes: int
    alert_score_drop_points: int
    alert_repeat_minutes: int
    alert_overwork_minutes: int
    alert_email_critical: bool
    games_enabled: bool
    weekly_report_enabled: bool
    data_retention_days: int
    monitoring_notice_text: str | None
    default_monitoring_notice: str = ""
    setup_completed_at: UtcDatetime | None
    updated_at: UtcDatetime


class SettingsUpdate(BaseModel):
    company_name: str | None = Field(default=None, min_length=2, max_length=150)
    legal_name: str | None = Field(default=None, max_length=200)
    contact_email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=1000)
    website: str | None = Field(default=None, max_length=255)
    logo_data_url: str | None = None
    brand_color: str | None = None
    weight_attendance: int | None = Field(default=None, ge=0, le=100)
    weight_active: int | None = Field(default=None, ge=0, le=100)
    weight_posture: int | None = Field(default=None, ge=0, le=100)
    weight_tasks: int | None = Field(default=None, ge=0, le=100)
    alert_inactivity_minutes: int | None = Field(default=None, ge=1, le=240)
    alert_bad_posture_minutes: int | None = Field(default=None, ge=1, le=240)
    alert_score_drop_points: int | None = Field(default=None, ge=1, le=100)
    alert_repeat_minutes: int | None = Field(default=None, ge=1, le=1440)
    alert_overwork_minutes: int | None = Field(default=None, ge=0, le=480)
    alert_email_critical: bool | None = None
    games_enabled: bool | None = None
    weekly_report_enabled: bool | None = None
    data_retention_days: int | None = Field(default=None, ge=30, le=3650)
    monitoring_notice_text: str | None = Field(default=None, max_length=5000)

    @field_validator("brand_color")
    @classmethod
    def _hex(cls, value: str | None) -> str | None:
        if value is not None and not HEX_RE.match(value):
            raise ValueError("Use a colour like #4F7CFF.")
        return value.upper() if value else value

    @field_validator("logo_data_url")
    @classmethod
    def _logo(cls, value: str | None) -> str | None:
        if value in (None, ""):
            return None
        if len(value) > MAX_LOGO_CHARS:
            raise ValueError("The logo is too large. Use a PNG, JPG or WebP image under 200 KB.")
        if not LOGO_RE.match(value):
            raise ValueError("The logo must be a PNG, JPG or WebP image.")
        return value

    @model_validator(mode="after")
    def _weights_together(self) -> "SettingsUpdate":
        weights = [self.weight_attendance, self.weight_active, self.weight_posture, self.weight_tasks]
        if any(w is not None for w in weights) and any(w is None for w in weights):
            raise ValueError("Send all four score weights together.")
        if all(w is not None for w in weights) and sum(weights) != 100:  # type: ignore[arg-type]
            raise ValueError("The four score weights must add up to 100.")
        return self


class SetupStep(BaseModel):
    key: str
    title: str
    done: bool
    count: int


class SetupStatus(BaseModel):
    completed: bool
    steps: list[SetupStep]
