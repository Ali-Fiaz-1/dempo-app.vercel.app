"""Efficiency scores (Part 4.1, SCOR-01 to SCOR-08, Annex B.3).

`ScoreRule`: weights, bands, the low-performer limit and the goal, valid from a date (SCOR-02). The rule for a day is the
newest one that starts on or before it. Stored scores keep the rule they were made with until they are recalculated.
`DailyScore`: one employee, one day: the four components, the weights used, the result and the reasons (SCOR-04).
"""

import uuid
from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.timeutil import utcnow
from app.models.mixins import Timestamps, UUIDPk


class ScoreRule(UUIDPk, Timestamps, Base):
    __tablename__ = "score_rules"

    effective_from: Mapped[date] = mapped_column(Date, unique=True, index=True, nullable=False)
    weight_attendance: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    weight_active: Mapped[int] = mapped_column(Integer, nullable=False, default=35)
    weight_posture: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    weight_tasks: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    band_excellent: Mapped[float] = mapped_column(Float, nullable=False, default=85)  # and above
    band_good: Mapped[float] = mapped_column(Float, nullable=False, default=70)
    band_needs_improvement: Mapped[float] = mapped_column(Float, nullable=False, default=50)  # below this: Low
    low_performer_below: Mapped[float] = mapped_column(Float, nullable=False, default=70)
    goal_score: Mapped[float] = mapped_column(Float, nullable=False, default=80)  # the monthly target every employee works toward
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))


class DailyScore(UUIDPk, Base):
    __tablename__ = "daily_scores"
    __table_args__ = (UniqueConstraint("employee_id", "work_date", name="uq_daily_scores_employee_date"),)

    employee_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("employees.id", ondelete="CASCADE"), index=True, nullable=False)
    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("branches.id", ondelete="CASCADE"), index=True, nullable=False)
    work_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    band: Mapped[str] = mapped_column(String(20), nullable=False)  # excellent | good | needs_improvement | low
    attendance: Mapped[float | None] = mapped_column(Float)
    active: Mapped[float | None] = mapped_column(Float)
    posture: Mapped[float | None] = mapped_column(Float)
    tasks: Mapped[float | None] = mapped_column(Float)
    weights: Mapped[dict] = mapped_column(JSON, nullable=False)  # {"attendance": 25, ...} as used
    reasons: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    facts: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)  # minutes and counts behind the components
    camera_coverage: Mapped[float] = mapped_column(Float, nullable=False, default=0)  # % of shift minutes with camera data
    is_final: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rule_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("score_rules.id", ondelete="SET NULL"))
    computed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    employee: Mapped["Employee"] = relationship(lazy="joined")  # noqa: F821
