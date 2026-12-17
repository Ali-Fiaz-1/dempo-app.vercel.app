"""AI suggestions, predictions and webhooks (Part 4.3, AGNT-01 to AGNT-05)."""

import secrets
import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select

from app.api.deps import DbSession, allowed_branch_ids, require
from app.api.scope import employee_in_scope, scoped_employees
from app.core.permissions import P
from app.models import Employee, Suggestion, User, Webhook
from app.schemas.suggestion import PredictionOut, RunOut, StatusIn, SuggestionOut, SuggestionPage, WebhookIn, WebhookOut
from app.services import agent, audit, webhooks
from app.services import attendance_service as att

router = APIRouter(tags=["AI suggestions"])

Manager = Annotated[User, Depends(require(P.AI_VIEW))]
Viewer = Annotated[User, Depends(require(P.AI_VIEW, P.AI_SELF))]
Admin = Annotated[User, Depends(require(P.SETTINGS_MANAGE))]


def _out(s: Suggestion) -> SuggestionOut:
    return SuggestionOut(
        id=s.id, rule=s.rule, priority=s.priority, title=s.title, evidence=s.evidence, action=s.action, employee_id=s.employee_id,
        employee_name=s.employee.full_name if s.employee else None, branch_id=s.branch_id, branch_name=s.branch.name, status=s.status,
        note=s.note, history=s.history, created_at=s.created_at, decided_at=s.decided_at,
    )


def _scope(user: User, query):
    allowed = allowed_branch_ids(user)
    return query if allowed is None else query.where(Suggestion.branch_id.in_(allowed))


@router.get("/suggestions", response_model=SuggestionPage, summary="Suggestions for managers, newest first")
def list_suggestions(user: Manager, db: DbSession, status: Literal["new", "accepted", "dismissed", "done"] | None = None, rule: int | None = None,
                     priority: Literal["low", "medium", "high"] | None = None, branch_id: uuid.UUID | None = None,
                     page: Annotated[int, Query(ge=1)] = 1, size: Annotated[int, Query(ge=1, le=100)] = 25) -> SuggestionPage:
    query = _scope(user, select(Suggestion))
    if status:
        query = query.where(Suggestion.status == status)
    if rule:
        query = query.where(Suggestion.rule == rule)
    if priority:
        query = query.where(Suggestion.priority == priority)
    if branch_id:
        query = query.where(Suggestion.branch_id == branch_id)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rank = {"high": 0, "medium": 1, "low": 2}
    rows = list(db.scalars(query.order_by(Suggestion.created_at.desc()).offset((page - 1) * size).limit(size)).unique())
    rows.sort(key=lambda s: (s.status != "new", rank[s.priority]))
    new = db.scalar(select(func.count()).select_from(_scope(user, select(Suggestion).where(Suggestion.status == "new")).subquery())) or 0
    return SuggestionPage(total=total, new=new, items=[_out(s) for s in rows])


@router.post("/suggestions/run", response_model=RunOut, summary="Apply the 11 rules now to everyone you can see")
def run_now(user: Manager, db: DbSession, request: Request) -> RunOut:
    employees = list(db.scalars(scoped_employees(user).where(Employee.status != "inactive")).unique())
    made = agent.run(db, employees)
    audit.record(db, "suggestions_run", user=user, entity="suggestion", details={"created": len(made)}, request=request)
    db.commit()
    return RunOut(created=len(made))


@router.post("/suggestions/{suggestion_id}/status", response_model=SuggestionOut, summary="Accept, dismiss or finish a suggestion, with a note")
def set_status(suggestion_id: uuid.UUID, body: StatusIn, user: Manager, db: DbSession, request: Request) -> SuggestionOut:
    row = db.scalar(_scope(user, select(Suggestion).where(Suggestion.id == suggestion_id)))
    if row is None:
        raise HTTPException(404, "Suggestion not found.")
    agent.decide(row, body.status, (body.note or "").strip() or None, user)
    audit.record(db, "suggestion_" + body.status, user=user, entity="suggestion", entity_id=row.id, details={"rule": row.rule}, request=request)
    db.commit()
    return _out(row)


# ---------------------------------------------------------------- prediction (AGNT-03)


def _prediction(db, employee: Employee) -> PredictionOut:
    from app.services import scoring

    today = att.today_local()
    rows = scoring.ensure(db, [employee], date.fromordinal(today.toordinal() - 27), today)
    p = agent.predict([(r.work_date, r.score) for r in rows])
    return PredictionOut(employee_id=employee.id, employee_name=employee.full_name, enough_data=p["enough_data"], days=p["days"], needed=p["needed"],
                         label=p["label"], expected=p["expected"], slope=p["slope"])


@router.get("/suggestions/prediction/me", response_model=PredictionOut, summary="My expected score for the next 7 days")
def my_prediction(user: Viewer, db: DbSession) -> PredictionOut:
    return _prediction(db, att.own_employee(user))


@router.get("/suggestions/prediction/{employee_id}", response_model=PredictionOut, summary="One employee's expected score for the next 7 days")
def employee_prediction(employee_id: uuid.UUID, user: Manager, db: DbSession) -> PredictionOut:
    return _prediction(db, employee_in_scope(db, user, employee_id))


# ---------------------------------------------------------------- webhooks (Super Admin)


def _hook_out(h: Webhook, secret: str | None = None) -> WebhookOut:
    return WebhookOut(id=h.id, name=h.name, url=h.url, events=h.events, is_active=h.is_active, last_status=h.last_status, last_at=h.last_at, secret=secret)


@router.get("/webhooks", response_model=list[WebhookOut], summary="Webhooks (Super Admin)")
def list_webhooks(user: Admin, db: DbSession) -> list[WebhookOut]:
    return [_hook_out(h) for h in db.scalars(select(Webhook).order_by(Webhook.created_at))]


@router.post("/webhooks", response_model=WebhookOut, status_code=201, summary="Add a webhook; the signing secret is shown once")
def add_webhook(body: WebhookIn, user: Admin, db: DbSession, request: Request) -> WebhookOut:
    webhooks.check_url(body.url)
    secret = secrets.token_urlsafe(32)
    hook = Webhook(name=body.name.strip(), url=body.url.strip(), secret=secret, events=sorted(set(body.events)), is_active=body.is_active)
    db.add(hook)
    db.flush()
    audit.record(db, "webhook_created", user=user, entity="webhook", entity_id=hook.id, details={"name": hook.name}, request=request)
    db.commit()
    return _hook_out(hook, secret)


@router.put("/webhooks/{hook_id}", response_model=WebhookOut, summary="Change a webhook")
def update_webhook(hook_id: uuid.UUID, body: WebhookIn, user: Admin, db: DbSession, request: Request) -> WebhookOut:
    hook = db.get(Webhook, hook_id)
    if hook is None:
        raise HTTPException(404, "Webhook not found.")
    if body.url.strip() != hook.url:
        webhooks.check_url(body.url)
    hook.name, hook.url, hook.events, hook.is_active = body.name.strip(), body.url.strip(), sorted(set(body.events)), body.is_active
    audit.record(db, "webhook_updated", user=user, entity="webhook", entity_id=hook.id, request=request)
    db.commit()
    return _hook_out(hook)


@router.delete("/webhooks/{hook_id}", status_code=204, summary="Delete a webhook")
def delete_webhook(hook_id: uuid.UUID, user: Admin, db: DbSession, request: Request) -> None:
    hook = db.get(Webhook, hook_id)
    if hook is None:
        raise HTTPException(404, "Webhook not found.")
    audit.record(db, "webhook_deleted", user=user, entity="webhook", entity_id=hook.id, details={"name": hook.name}, request=request)
    db.delete(hook)
    db.commit()


@router.post("/webhooks/{hook_id}/test", response_model=WebhookOut, summary="Send a test call")
def test_webhook(hook_id: uuid.UUID, user: Admin, db: DbSession) -> WebhookOut:
    hook = db.get(Webhook, hook_id)
    if hook is None:
        raise HTTPException(404, "Webhook not found.")
    from app.core.timeutil import utcnow

    hook.last_status = webhooks.post(hook, "test", {"message": "This is a test call from DEMPO."})
    hook.last_at = utcnow()
    db.commit()
    return _hook_out(hook)
