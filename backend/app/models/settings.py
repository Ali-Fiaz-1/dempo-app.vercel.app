"""Company-wide settings: one row (Part 2.6 settings centre and setup wizard)."""

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import Timestamps, UUIDPk

# Annex B.3 default weights of the efficiency score (D5). They always add up to 100.
DEFAULT_WEIGHTS = {"weight_attendance": 25, "weight_active": 35, "weight_posture": 15, "weight_tasks": 25}


class CompanySettings(UUIDPk, Timestamps, Base):
    __tablename__ = "company_settings"

    company_name: Mapped[str] = mapped_column(String(150), nullable=False, default="DEMPO")
    legal_name: Mapped[str | None] = mapped_column(String(200))
    contact_email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(30))
    address: Mapped[str | None] = mapped_column(Text)
    website: Mapped[str | None] = mapped_column(String(255))
    # Small logo as a data URL (PNG/JPG/SVG, at most ~200 KB) so it works without file storage.
    logo_data_url: Mapped[str | None] = mapped_column(Text)
    brand_color: Mapped[str] = mapped_column(String(7), nullable=False, default="#4F7CFF")

    weight_attendance: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    weight_active: Mapped[int] = mapped_column(Integer, nullable=False, default=35)
    weight_posture: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    weight_tasks: Mapped[int] = mapped_column(Integer, nullable=False, default=25)

    # Part 4.2 alert limits (Annex B.1): 15 min no movement, 10 min bad posture, 15 points below the 7-day average,
    # the same alert not repeated within 30 min, overwork = still at the seat this long after the shift ends.
    alert_inactivity_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    alert_bad_posture_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    alert_score_drop_points: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    alert_repeat_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    alert_overwork_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    alert_email_critical: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    games_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)  # the break games (Games page)

    weekly_report_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)  # Monday summary e-mail to managers

    # NFR-05: how long per-minute AI results are kept before they are deleted.
    data_retention_days: Mapped[int] = mapped_column(Integer, nullable=False, default=365)

    # AUTH-11: the client's own wording; empty means the default text in the server settings.
    monitoring_notice_text: Mapped[str | None] = mapped_column(Text)

    # Set when the Super Admin finishes the setup wizard.
    setup_completed_at: Mapped[datetime | None] = mapped_column(DateTime)
