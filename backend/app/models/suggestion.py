"""AI suggestions (Part 4.3, AGNT-01 and AGNT-05) and webhooks (outgoing calls to other systems)."""

import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.timeutil import utcnow
from app.models.mixins import Timestamps, UUIDPk


class Suggestion(UUIDPk, Base):
    __tablename__ = "suggestions"

    rule: Mapped[int] = mapped_column(Integer, nullable=False, index=True)  # rule number in Annex B.4
    priority: Mapped[str] = mapped_column(String(10), nullable=False)  # low | medium | high
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    evidence: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # lines with numbers and dates
    action: Mapped[str] = mapped_column(String(300), nullable=False)  # the recommended action
    employee_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("employees.id", ondelete="CASCADE"), index=True)
    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("branches.id", ondelete="CASCADE"), index=True, nullable=False)
    dedupe_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)  # one per rule, subject and day
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="new")  # new | accepted | dismissed | done
    note: Mapped[str | None] = mapped_column(String(500))
    history: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # [{status, note, by, at}]
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False, index=True)
    decided_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime)

    employee: Mapped["Employee | None"] = relationship(lazy="joined")  # noqa: F821
    branch: Mapped["Branch"] = relationship(lazy="joined")  # noqa: F821


class Webhook(UUIDPk, Timestamps, Base):
    __tablename__ = "webhooks"

    name: Mapped[str] = mapped_column(String(80), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    secret: Mapped[str] = mapped_column(String(80), nullable=False)  # signs each call (HMAC SHA-256)
    events: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # alert, suggestion
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_status: Mapped[str | None] = mapped_column(String(120))
    last_at: Mapped[datetime | None] = mapped_column(DateTime)
