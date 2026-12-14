"""Task rules (TASK-01 to 05).

Board moves (TASK-02, TASK-03); every other move is refused:
  assignee: To Do -> In Progress, In Progress -> Review ("Mark as Completed")
  manager:  Review -> Done (approve), Review -> In Progress (return)
A manager is a user with tasks.manage whose scope covers the assignee (Super Admin: everyone; Branch Manager: own
branch). Nobody approves a task assigned to themselves.

TASK-05: completed = Done; on time = sent to Review (Mark as Completed) no later than the due time.
"""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.api.deps import has_permission
from app.api.scope import limit_to_scope
from app.core.permissions import P
from app.models import Employee, Task, User
from app.schemas.tasks import AssigneeOut, AttachmentOut, CommentOut, PersonOut, TaskDetail, TaskOut, TaskStats
from app.services import attendance_service as att

ASSIGNEE_MOVES = {("todo", "in_progress"), ("in_progress", "review")}
MANAGER_MOVES = {("review", "done"), ("review", "in_progress")}
STATUSES = ("todo", "in_progress", "review", "done")


def is_assignee(user: User, task: Task) -> bool:
    return user.employee is not None and user.employee.id == task.assignee_id


def visible_tasks(user: User) -> Select:
    """Managers and viewers: tasks of employees in their scope. Everyone also sees tasks assigned to themselves."""
    query = select(Task).join(Employee, Task.assignee_id == Employee.id)
    if has_permission(user, P.TASKS_MANAGE, P.TASKS_VIEW):
        return limit_to_scope(query, user)
    return query.where(Employee.user_id == user.id)


def get_visible(db: Session, user: User, task_id: uuid.UUID) -> Task:
    task = db.scalar(visible_tasks(user).where(Task.id == task_id))
    if task is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found.")
    return task


def can_manage(db: Session, user: User, task: Task) -> bool:
    if not has_permission(user, P.TASKS_MANAGE):
        return False
    return db.scalar(limit_to_scope(select(Employee.id), user).where(Employee.id == task.assignee_id)) is not None


def allowed_moves(db: Session, user: User, task: Task, manager: bool | None = None) -> list[str]:
    manager = can_manage(db, user, task) if manager is None else manager
    moves = set()
    if is_assignee(user, task):
        moves |= {to for frm, to in ASSIGNEE_MOVES if frm == task.status}
    if manager and not is_assignee(user, task):
        moves |= {to for frm, to in MANAGER_MOVES if frm == task.status}
    return [s for s in STATUSES if s in moves]


def apply_move(task: Task, to: str) -> None:
    now = att.utcnow()
    if to == "in_progress" and task.started_at is None:
        task.started_at = now
    if to == "review":
        task.submitted_at = now
    task.completed_at = now if to == "done" else None
    task.status = to


def is_overdue(task: Task) -> bool:
    return task.status != "done" and task.due_at < att.utcnow()


def on_time(task: Task) -> bool | None:
    if task.status != "done":
        return None
    return task.submitted_at is not None and task.submitted_at <= task.due_at


def _person(user: User | None) -> PersonOut | None:
    return PersonOut(id=user.id, full_name=user.full_name, avatar_url=user.avatar_url) if user else None


def to_out(db: Session, user: User, task: Task, *, detail: bool = False) -> TaskOut | TaskDetail:
    manager = can_manage(db, user, task)
    data = dict(
        id=task.id, title=task.title, description=task.description, priority=task.priority, status=task.status,
        due_at=task.due_at, due_local=att.to_local(task.due_at).strftime("%Y-%m-%d %H:%M"), is_overdue=is_overdue(task),
        completed_on_time=on_time(task), assignee=AssigneeOut.model_validate(task.assignee), created_by=_person(task.created_by),
        started_at=task.started_at, submitted_at=task.submitted_at, completed_at=task.completed_at,
        created_at=task.created_at, updated_at=task.updated_at,
        attachments=[
            AttachmentOut(id=a.id, filename=a.filename, content_type=a.content_type, size_bytes=a.size_bytes,
                          uploaded_by=_person(a.uploaded_by), created_at=a.created_at)
            for a in task.attachments
        ],
        comment_count=len(task.comments), allowed_moves=allowed_moves(db, user, task, manager), can_edit=manager,
    )
    if not detail:
        return TaskOut(**data)
    comments = [CommentOut(id=c.id, body=c.body, author=_person(c.author), created_at=c.created_at) for c in task.comments]
    return TaskDetail(**data, comments=comments)


def stats(tasks: list[Task]) -> TaskStats:
    by_status = dict.fromkeys(STATUSES, 0)
    for task in tasks:
        by_status[task.status] += 1
    total, done = len(tasks), by_status["done"]
    in_time = sum(1 for t in tasks if on_time(t))
    return TaskStats(
        total=total, by_status=by_status, completed=done,
        completed_pct=round(100 * done / total, 1) if total else None,
        on_time=in_time, on_time_pct=round(100 * in_time / done, 1) if done else None,
        overdue=sum(1 for t in tasks if is_overdue(t)),
    )
