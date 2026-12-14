import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, LargeBinary, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.timeutil import utcnow
from app.models.mixins import Timestamps, UUIDPk


class Task(UUIDPk, Timestamps, Base):
    """TASK-01 to 05. Board columns: todo -> in_progress -> review -> done (see app/services/tasks_service.py)."""

    __tablename__ = "tasks"
    __table_args__ = (Index("ix_tasks_assignee_status", "assignee_id", "status"),)

    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    assignee_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    branch_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("branches.id", ondelete="CASCADE"), index=True, nullable=False)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    priority: Mapped[str] = mapped_column(String(10), nullable=False, default="medium")  # low | medium | high
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="todo")  # todo | in_progress | review | done
    due_at: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)  # last "Mark as Completed" (sent to Review)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)  # approved to Done

    assignee: Mapped["Employee"] = relationship(lazy="joined")  # noqa: F821
    created_by: Mapped["User | None"] = relationship(lazy="joined")  # noqa: F821
    attachments: Mapped[list["TaskAttachment"]] = relationship(
        back_populates="task", order_by="TaskAttachment.created_at", cascade="all, delete-orphan", passive_deletes=True
    )
    comments: Mapped[list["TaskComment"]] = relationship(
        back_populates="task", order_by="TaskComment.created_at", cascade="all, delete-orphan", passive_deletes=True
    )


class TaskComment(UUIDPk, Base):
    """TASK-03: comments show the author and the time."""

    __tablename__ = "task_comments"

    task_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("tasks.id", ondelete="CASCADE"), index=True, nullable=False)
    author_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    task: Mapped[Task] = relationship(back_populates="comments")
    author: Mapped["User | None"] = relationship(lazy="joined")  # noqa: F821


class TaskAttachment(UUIDPk, Base):
    """TASK-01: up to 5 files of 10 MB per task. Bytes live in the database, like employee documents."""

    __tablename__ = "task_attachments"

    task_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("tasks.id", ondelete="CASCADE"), index=True, nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(50), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False, deferred=True)
    uploaded_by_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    task: Mapped[Task] = relationship(back_populates="attachments")
    uploaded_by: Mapped["User | None"] = relationship(lazy="joined")  # noqa: F821
