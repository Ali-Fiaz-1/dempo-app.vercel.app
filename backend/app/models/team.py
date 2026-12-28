import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import Timestamps, UUIDPk


class Team(UUIDPk, Timestamps, Base):
    """A named group of employees with one lead. Meetings, tasks and chat reuse it."""

    __tablename__ = "teams"

    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("branches.id", ondelete="CASCADE"), nullable=False, index=True)
    lead_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    members: Mapped[list["TeamMember"]] = relationship(back_populates="team", cascade="all, delete-orphan")
    lead = relationship("User", foreign_keys=[lead_user_id])
    branch = relationship("Branch")

    __table_args__ = (UniqueConstraint("branch_id", "name", name="uq_team_branch_name"),)


class TeamMember(UUIDPk, Base):
    __tablename__ = "team_members"

    team_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)

    team: Mapped[Team] = relationship(back_populates="members")
    employee = relationship("Employee")

    __table_args__ = (UniqueConstraint("team_id", "employee_id", name="uq_team_member"),)
