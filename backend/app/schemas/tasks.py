import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel, UtcDatetime

Priority = Literal["low", "medium", "high"]
TaskStatus = Literal["todo", "in_progress", "review", "done"]


class TaskCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    assignee_id: uuid.UUID  # an employee
    due_at: datetime  # without a time zone it is read as Pakistan time, e.g. 2026-12-20T18:00
    priority: Priority = "medium"


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    assignee_id: uuid.UUID | None = None
    due_at: datetime | None = None
    priority: Priority | None = None


class TaskMove(BaseModel):
    to: TaskStatus
    comment: str | None = Field(default=None, max_length=2000)  # stored as a task comment (e.g. why it was returned)


class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=2000)


class PersonOut(ORMModel):
    id: uuid.UUID
    full_name: str
    avatar_url: str | None = None


class AssigneeOut(ORMModel):
    id: uuid.UUID
    employee_code: str
    full_name: str
    photo_url: str | None
    branch_id: uuid.UUID


class AttachmentOut(ORMModel):
    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    uploaded_by: PersonOut | None
    created_at: UtcDatetime


class CommentOut(ORMModel):
    id: uuid.UUID
    body: str
    author: PersonOut | None
    created_at: UtcDatetime


class TaskOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    priority: Priority
    status: TaskStatus
    due_at: UtcDatetime
    due_local: str  # YYYY-MM-DD HH:MM in Pakistan time
    is_overdue: bool  # TASK-04: past the due time and not Done
    completed_on_time: bool | None  # set once Done: sent to Review before the due time
    assignee: AssigneeOut
    created_by: PersonOut | None
    started_at: UtcDatetime | None
    submitted_at: UtcDatetime | None
    completed_at: UtcDatetime | None
    created_at: UtcDatetime
    updated_at: UtcDatetime
    attachments: list[AttachmentOut]
    comment_count: int
    allowed_moves: list[TaskStatus]  # the columns the signed-in user may move this task to
    can_edit: bool


class TaskDetail(TaskOut):
    comments: list[CommentOut]


class TaskStats(BaseModel):
    """TASK-05. Tasks counted: those due in the chosen period (default: all)."""

    total: int
    by_status: dict[str, int]
    completed: int
    completed_pct: float | None  # 100 x Done / total
    on_time: int
    on_time_pct: float | None  # 100 x Done on time / Done
    overdue: int
