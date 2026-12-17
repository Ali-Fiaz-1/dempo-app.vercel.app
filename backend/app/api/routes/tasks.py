"""Tasks: create and assign, board moves, comments, attachments, overdue and statistics (TASK-01 to 05)."""

import uuid
from datetime import datetime
from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, require
from app.api.scope import employee_in_scope
from app.core.config import settings
from app.core.permissions import P
from app.models import Employee, Task, TaskAttachment, TaskComment, User
from app.schemas.common import Page
from app.schemas.tasks import AttachmentOut, CommentCreate, CommentOut, Priority, TaskCreate, TaskDetail, TaskMove, TaskOut, TaskStats, TaskStatus, TaskUpdate
from app.services import attendance_service as att
from app.services import audit, documents
from app.services import notifications as notes
from app.services import tasks_service as svc

router = APIRouter(prefix="/tasks", tags=["Tasks"])

Manager = Annotated[User, Depends(require(P.TASKS_MANAGE))]
AnyTasks = Depends(require(P.TASKS_MANAGE, P.TASKS_VIEW, P.TASKS_SELF))


def _assignee(db: Session, user: User, employee_id: uuid.UUID) -> Employee:
    employee = employee_in_scope(db, user, employee_id)
    if employee.status == "inactive":
        raise HTTPException(422, "This employee is inactive and cannot get new tasks.")
    return employee


def _managed(db: Session, user: User, task_id: uuid.UUID) -> Task:
    task = svc.get_visible(db, user, task_id)
    if not svc.can_manage(db, user, task):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the manager of this task can do this.")
    return task


def _tell_assignee(db: Session, task: Task, kind: str, title: str, body: str | None = None) -> None:
    notes.notify(db, task.assignee.user_id, kind=kind, title=title, body=body, link=f"/tasks/{task.id}", entity="task", entity_id=task.id)


# ---------------------------------------------------------------- list, create, edit, delete


@router.get("", response_model=Page[TaskOut], dependencies=[AnyTasks], summary="Tasks I may see (board and list)")
def list_tasks(
    user: CurrentUser,
    db: DbSession,
    status_filter: Annotated[TaskStatus | None, Query(alias="status")] = None,
    assignee_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    priority: Priority | None = None,
    overdue: bool | None = None,
    mine: Annotated[bool, Query(description="Only tasks assigned to me")] = False,
    search: str | None = None,
    due_from: datetime | None = None,
    due_to: datetime | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
) -> Page[TaskOut]:
    query = svc.visible_tasks(user)
    if status_filter:
        query = query.where(Task.status == status_filter)
    if assignee_id:
        query = query.where(Task.assignee_id == assignee_id)
    if branch_id:
        query = query.where(Task.branch_id == branch_id)
    if priority:
        query = query.where(Task.priority == priority)
    if mine:
        query = query.where(Employee.user_id == user.id)
    if search:
        like = f"%{search.strip()}%"
        query = query.where(or_(Task.title.ilike(like), Employee.full_name.ilike(like)))
    if due_from:
        query = query.where(Task.due_at >= att.to_utc(due_from))
    if due_to:
        query = query.where(Task.due_at <= att.to_utc(due_to))
    if overdue is not None:
        late = (Task.status != "done") & (Task.due_at < att.utcnow())
        query = query.where(late if overdue else ~late)
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    rows = db.scalars(query.order_by(Task.due_at, Task.created_at).offset((page - 1) * page_size).limit(page_size)).unique()
    return Page(items=[svc.to_out(db, user, t) for t in rows], total=total, page=page, page_size=page_size)


@router.get("/stats", response_model=TaskStats, dependencies=[AnyTasks], summary="Completed and on-time percentages (TASK-05)")
def task_stats(
    user: CurrentUser,
    db: DbSession,
    employee_id: uuid.UUID | None = None,
    branch_id: uuid.UUID | None = None,
    due_from: datetime | None = None,
    due_to: datetime | None = None,
) -> TaskStats:
    query = svc.visible_tasks(user)
    if employee_id:
        query = query.where(Task.assignee_id == employee_id)
    if branch_id:
        query = query.where(Task.branch_id == branch_id)
    if due_from:
        query = query.where(Task.due_at >= att.to_utc(due_from))
    if due_to:
        query = query.where(Task.due_at <= att.to_utc(due_to))
    return svc.stats(list(db.scalars(query).unique()))


@router.get("/summary", dependencies=[AnyTasks], summary="How many tasks are due in a month, by board column")
def task_summary(user: CurrentUser, db: DbSession, month: str | None = None) -> dict:
    import re

    from app.services import wallet

    if month and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Month must look like 2026-12.")
    start, end = wallet.month_range(month)
    return {"month": start.strftime("%Y-%m"), **wallet.task_counts(db, svc.visible_tasks(user), start, end)}


@router.post("", response_model=TaskDetail, status_code=status.HTTP_201_CREATED, summary="Create and assign a task (TASK-01)")
def create_task(body: TaskCreate, actor: Manager, request: Request, db: DbSession) -> TaskDetail:
    employee = _assignee(db, actor, body.assignee_id)
    due = att.to_utc(body.due_at)
    if due <= att.utcnow():
        raise HTTPException(422, "The due time must be in the future.")
    task = Task(
        title=body.title.strip(), description=body.description, assignee_id=employee.id, branch_id=employee.branch_id,
        created_by_id=actor.id, priority=body.priority, status="todo", due_at=due,
    )
    task.assignee = employee
    db.add(task)
    db.flush()
    _tell_assignee(db, task, "task_assigned", f"New task: {task.title}", f"Due {att.to_local(due).strftime('%d %b %Y, %H:%M')}. Priority: {task.priority}.")
    audit.record(db, "task_created", user=actor, entity="task", entity_id=task.id, details={"assignee": employee.employee_code}, request=request)
    db.commit()
    db.refresh(task)
    return svc.to_out(db, actor, task, detail=True)


@router.get("/{task_id}", response_model=TaskDetail, dependencies=[AnyTasks], summary="One task with its comments")
def get_task(task_id: uuid.UUID, user: CurrentUser, db: DbSession) -> TaskDetail:
    return svc.to_out(db, user, svc.get_visible(db, user, task_id), detail=True)


@router.patch("/{task_id}", response_model=TaskDetail, summary="Edit title, description, assignee, due time or priority")
def update_task(task_id: uuid.UUID, body: TaskUpdate, actor: Manager, request: Request, db: DbSession) -> TaskDetail:
    task = _managed(db, actor, task_id)
    changes = body.model_dump(exclude_unset=True)
    if task.status == "done" and changes:
        raise HTTPException(status.HTTP_409_CONFLICT, "A Done task cannot be edited.")
    for field in ("title", "description", "priority"):
        if field in changes and (changes[field] is not None or field == "description"):
            setattr(task, field, changes[field].strip() if field == "title" else changes[field])
    if changes.get("due_at") is not None:
        task.due_at = att.to_utc(changes["due_at"])
    reassigned = changes.get("assignee_id") is not None and changes["assignee_id"] != task.assignee_id
    if reassigned:
        employee = _assignee(db, actor, changes["assignee_id"])
        task.assignee_id, task.branch_id, task.assignee = employee.id, employee.branch_id, employee
    db.flush()
    if reassigned:
        _tell_assignee(db, task, "task_assigned", f"New task: {task.title}", f"Due {att.to_local(task.due_at).strftime('%d %b %Y, %H:%M')}.")
    elif changes:
        _tell_assignee(db, task, "task_updated", f"Task changed: {task.title}")
    audit.record(db, "task_updated", user=actor, entity="task", entity_id=task.id, details={"fields": sorted(changes)}, request=request)
    db.commit()
    db.refresh(task)
    return svc.to_out(db, actor, task, detail=True)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a task")
def delete_task(task_id: uuid.UUID, actor: Manager, request: Request, db: DbSession) -> None:
    task = _managed(db, actor, task_id)
    audit.record(db, "task_deleted", user=actor, entity="task", entity_id=task.id, details={"title": task.title}, request=request)
    db.delete(task)
    db.commit()


# ---------------------------------------------------------------- board moves (TASK-02, TASK-03)


@router.post("/{task_id}/move", response_model=TaskDetail, dependencies=[AnyTasks], summary="Move on the board; only the allowed moves work")
def move_task(task_id: uuid.UUID, body: TaskMove, user: CurrentUser, request: Request, db: DbSession) -> TaskDetail:
    task = svc.get_visible(db, user, task_id)
    if body.to not in svc.allowed_moves(db, user, task):
        if task.status == "review" and body.to in ("done", "in_progress") and svc.is_assignee(user, task):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Your manager approves or returns a task in Review. You cannot approve your own task.")
        raise HTTPException(status.HTTP_409_CONFLICT, f"A task cannot be moved from {task.status} to {body.to} by you.")
    before = task.status
    svc.apply_move(task, body.to)
    if body.comment and body.comment.strip():
        db.add(TaskComment(task_id=task.id, author_id=user.id, body=body.comment.strip(), created_at=att.utcnow()))
    if body.to == "review":
        notes.notify(db, task.created_by_id, kind="task_review", title=f"Ready for review: {task.title}",
                     body=f"{task.assignee.full_name} marked the task as completed.", link=f"/tasks/{task.id}", entity="task", entity_id=task.id)
    elif body.to == "done":
        _tell_assignee(db, task, "task_approved", f"Task approved: {task.title}")
    elif before == "review":
        _tell_assignee(db, task, "task_returned", f"Task returned: {task.title}", body.comment)
    audit.record(db, "task_moved", user=user, entity="task", entity_id=task.id, details={"from": before, "to": body.to}, request=request)
    db.commit()
    db.refresh(task)
    return svc.to_out(db, user, task, detail=True)


# ---------------------------------------------------------------- comments


@router.post("/{task_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED, dependencies=[AnyTasks], summary="Add a comment")
def add_comment(task_id: uuid.UUID, body: CommentCreate, user: CurrentUser, db: DbSession) -> CommentOut:
    task = svc.get_visible(db, user, task_id)
    comment = TaskComment(task_id=task.id, author_id=user.id, body=body.body.strip(), created_at=att.utcnow())
    db.add(comment)
    db.flush()
    for recipient in {task.assignee.user_id, task.created_by_id} - {user.id, None}:
        notes.notify(db, recipient, kind="task_comment", title=f"New comment on: {task.title}", body=comment.body[:300],
                     link=f"/tasks/{task.id}", entity="task", entity_id=task.id)
    db.commit()
    db.refresh(comment)
    return CommentOut.model_validate(comment)


# ---------------------------------------------------------------- attachments (TASK-01)


def _attachment(db: Session, task: Task, attachment_id: uuid.UUID) -> TaskAttachment:
    item = db.get(TaskAttachment, attachment_id)
    if item is None or item.task_id != task.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attachment not found.")
    return item


@router.post("/{task_id}/attachments", response_model=AttachmentOut, status_code=status.HTTP_201_CREATED, dependencies=[AnyTasks],
             summary="Attach a PDF, JPG or PNG (max 5 per task, 10 MB each)")
def add_attachment(task_id: uuid.UUID, user: CurrentUser, request: Request, db: DbSession,
                   file: Annotated[UploadFile, File(description="PDF, JPG or PNG")]) -> AttachmentOut:
    task = svc.get_visible(db, user, task_id)
    if not (svc.can_manage(db, user, task) or svc.is_assignee(user, task)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the manager or the assignee can attach files.")
    if len(task.attachments) >= settings.max_task_attachments:
        raise HTTPException(status.HTTP_409_CONFLICT, f"A task can have at most {settings.max_task_attachments} attachments.")
    data = file.file.read(documents.max_bytes() + 1)
    filename = documents.clean_filename(file.filename)
    content_type = documents.check_upload(filename, data)
    item = TaskAttachment(task_id=task.id, filename=filename, content_type=content_type, size_bytes=len(data), content=data,
                          uploaded_by_id=user.id, created_at=att.utcnow())
    db.add(item)
    db.flush()
    audit.record(db, "task_attachment_added", user=user, entity="task", entity_id=task.id, details={"file": filename, "bytes": len(data)}, request=request)
    db.commit()
    db.refresh(item)
    return AttachmentOut.model_validate(item)


@router.get("/{task_id}/attachments/{attachment_id}/download", dependencies=[AnyTasks], summary="Download an attachment")
def download_attachment(task_id: uuid.UUID, attachment_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    item = _attachment(db, svc.get_visible(db, user, task_id), attachment_id)
    return Response(
        content=item.content, media_type=item.content_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(item.filename)}", "X-Content-Type-Options": "nosniff"},
    )


@router.delete("/{task_id}/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[AnyTasks], summary="Remove an attachment")
def delete_attachment(task_id: uuid.UUID, attachment_id: uuid.UUID, user: CurrentUser, request: Request, db: DbSession) -> None:
    task = svc.get_visible(db, user, task_id)
    item = _attachment(db, task, attachment_id)
    if not (svc.can_manage(db, user, task) or item.uploaded_by_id == user.id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the manager or the person who attached it can remove it.")
    audit.record(db, "task_attachment_removed", user=user, entity="task", entity_id=task.id, details={"file": item.filename}, request=request)
    db.delete(item)
    db.commit()
