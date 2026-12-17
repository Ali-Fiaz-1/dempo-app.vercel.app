"""Efficiency scores (Part 4.1): daily scores with breakdown, rankings, bands, goal progress and score rules.

Scores are computed on demand and stored (see app/services/scoring.py); a live score is at most 60 s old (SCOR-05).
"""

import uuid
from collections import defaultdict
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select

from app.api.deps import DbSession, allowed_branch_ids, require
from app.api.scope import employee_in_scope, scoped_employees
from app.core.permissions import P
from app.models import Branch, DailyScore, Employee, ScoreRule, User
from app.schemas.score import (
    LABELS,
    BranchScore,
    Component,
    GoalRow,
    Goals,
    Rankings,
    RankRow,
    RecalcIn,
    RecalcOut,
    RuleIn,
    RuleOut,
    ScoreOut,
)
from app.services import attendance_service as att
from app.services import audit, scoring
from app.services import company_settings as svc

router = APIRouter(tags=["Efficiency scores"])

Viewer = Annotated[User, Depends(require(P.SCORES_VIEW, P.SCORES_SELF))]
Manager = Annotated[User, Depends(require(P.SCORES_VIEW))]
Admin = Annotated[User, Depends(require(P.SETTINGS_MANAGE))]


def components(s: DailyScore) -> list[Component]:
    values = {"attendance": s.attendance, "active": s.active, "posture": s.posture, "tasks": s.tasks}
    used = sum(s.weights.get(k, 0) for k, v in values.items() if v is not None)
    out = []
    for key, value in values.items():
        weight = s.weights.get(key, 0)
        included = value is not None and weight > 0
        out.append(Component(key=key, label=LABELS[key], value=value, weight=weight, included=included,
                             points=round(weight * value / used, 1) if included and used else 0.0))
    last = next((c for c in reversed(out) if c.included), None)
    if last is not None:  # SCOR-04: the points add up to the score exactly (rounding goes to the last part)
        last.points = round(s.score - sum(c.points for c in out if c is not last), 1)
    return out


def score_out(s: DailyScore) -> ScoreOut:
    e = s.employee
    return ScoreOut(
        employee_id=e.id, employee_name=e.full_name, employee_code=e.employee_code, branch_id=e.branch_id,
        branch_name=e.branch.name, work_date=s.work_date, score=s.score, band=s.band, components=components(s),
        reasons=s.reasons, facts=s.facts, camera_coverage=s.camera_coverage, is_final=s.is_final, computed_at=s.computed_at,
    )


def _employees(db, user: User, branch_id: uuid.UUID | None) -> list[Employee]:
    query = scoped_employees(user).where(Employee.status != "inactive")
    if branch_id:
        allowed = allowed_branch_ids(user)
        if allowed is not None and branch_id not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You cannot see that branch.")
        query = query.where(Employee.branch_id == branch_id)
    return list(db.scalars(query).unique())


def period_range(period: str, day: date) -> tuple[date, date]:
    if period == "day":
        return day, day
    if period == "week":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=6)
    start = day.replace(day=1)
    return start, (start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


# ---------------------------------------------------------------- scores


@router.get("/scores", response_model=list[ScoreOut], summary="Everyone's score for a day, within your scope")
def day_scores(user: Viewer, db: DbSession, day: Annotated[date | None, Query(alias="date")] = None,
               branch_id: uuid.UUID | None = None) -> list[ScoreOut]:
    day = day or att.today_local()
    rows = scoring.ensure(db, _employees(db, user, branch_id), day, day)
    return sorted((score_out(s) for s in rows), key=lambda r: -r.score)


@router.get("/scores/me", response_model=list[ScoreOut], summary="My daily scores with breakdown")
def my_scores(user: Viewer, db: DbSession, start: date | None = None, end: date | None = None) -> list[ScoreOut]:
    employee = att.own_employee(user)
    end = end or att.today_local()
    start = start or end - timedelta(days=29)
    _check_range(start, end)
    return [score_out(s) for s in scoring.ensure(db, [employee], start, end)]


@router.get("/scores/employee/{employee_id}", response_model=list[ScoreOut], summary="One employee's daily scores with breakdown")
def employee_scores(employee_id: uuid.UUID, user: Viewer, db: DbSession, start: date | None = None, end: date | None = None) -> list[ScoreOut]:
    employee = employee_in_scope(db, user, employee_id)
    end = end or att.today_local()
    start = start or end - timedelta(days=29)
    _check_range(start, end)
    return [score_out(s) for s in scoring.ensure(db, [employee], start, end)]


def _check_range(start: date, end: date) -> None:
    if end < start or (end - start).days > 92:
        raise HTTPException(422, "Choose a range of at most 3 months.")


# ---------------------------------------------------------------- rankings, bands, branch scores (SCOR-03, 06, 07)


@router.get("/scores/rankings", response_model=Rankings, summary="Top 10, bottom 10, top performer, bands and branch scores")
def rankings(user: Manager, db: DbSession, period: Literal["day", "week", "month"] = "day",
             day: Annotated[date | None, Query(alias="date")] = None, branch_id: uuid.UUID | None = None) -> Rankings:
    start, end = period_range(period, day or att.today_local())
    employees = _employees(db, user, branch_id)
    rows = scoring.ensure(db, employees, start, end)
    rule = scoring.Rules(db).on(min(end, att.today_local()))
    per: dict = defaultdict(list)
    for s in rows:
        per[s.employee_id].append(s.score)
    by_id = {e.id: e for e in employees}
    ranked = sorted(((sum(v) / len(v), len(v), by_id[k]) for k, v in per.items() if k in by_id), key=lambda x: (-x[0], x[2].full_name))

    def row(i: int, avg: float, days: int, e: Employee) -> RankRow:
        avg = round(avg + 1e-9, 1)
        return RankRow(rank=i, employee_id=e.id, employee_name=e.full_name, employee_code=e.employee_code, branch_name=e.branch.name,
                       photo_url=e.photo_url, average=avg, band=rule.band(avg), days=days)

    all_rows = [row(i + 1, a, d, e) for i, (a, d, e) in enumerate(ranked)]
    bands = {b: 0 for b in scoring.BANDS}
    for r in all_rows:
        bands[r.band] += 1
    branch_rows: dict = defaultdict(list)
    for s in rows:
        branch_rows[s.branch_id].append(s.score)
    branches = []
    for b in db.scalars(select(Branch).order_by(Branch.name)):
        if b.id not in {e.branch_id for e in employees}:
            continue
        scores = branch_rows.get(b.id, [])
        branches.append(BranchScore(branch_id=b.id, branch_name=b.name, average=round(sum(scores) / len(scores) + 1e-9, 1) if scores else None,
                                    employees=len({s.employee_id for s in rows if s.branch_id == b.id})))
    every = [s.score for s in rows]
    return Rankings(
        period=period, start=start, end=end, company_average=round(sum(every) / len(every) + 1e-9, 1) if every else None,
        top_performer=all_rows[0] if all_rows and all_rows[0].average > 0 else None, top=all_rows[:10], bottom=list(reversed(all_rows[-10:])),
        low_performers=[r for r in reversed(all_rows) if r.average < rule.low_performer_below], bands=bands, branches=branches,
        low_performer_below=rule.low_performer_below,
    )


# ---------------------------------------------------------------- goal progress


def _goals(db, employees: list[Employee], month: date) -> Goals:
    start, end = period_range("month", month)
    rule = scoring.Rules(db).on(min(end, att.today_local()))
    per: dict = defaultdict(list)
    for s in scoring.ensure(db, employees, start, end):
        per[s.employee_id].append(s.score)
    rows = []
    for e in sorted(employees, key=lambda x: x.full_name):
        scores = per.get(e.id, [])
        avg = round(sum(scores) / len(scores) + 1e-9, 1) if scores else None
        rows.append(GoalRow(
            employee_id=e.id, employee_name=e.full_name, employee_code=e.employee_code, branch_name=e.branch.name,
            goal=rule.goal_score, average=avg, days_scored=len(scores), days_at_goal=sum(1 for s in scores if s >= rule.goal_score),
            progress=round(min(100.0, 100 * avg / rule.goal_score), 1) if avg is not None else 0.0,
            on_track=avg is not None and avg >= rule.goal_score,
        ))
    return Goals(month=start.strftime("%Y-%m"), goal=rule.goal_score, rows=rows)


def _month(value: str | None) -> date:
    if not value:
        return att.today_local()
    try:
        year, month = (int(x) for x in value.split("-"))
        return date(year, month, 1)
    except ValueError as exc:
        raise HTTPException(422, "Month must look like 2026-12.") from exc


@router.get("/scores/goals", response_model=Goals, summary="Goal progress for the month, within your scope")
def goals(user: Manager, db: DbSession, month: str | None = None, branch_id: uuid.UUID | None = None) -> Goals:
    return _goals(db, _employees(db, user, branch_id), _month(month))


@router.get("/scores/me/goal", response_model=GoalRow, summary="My goal progress for the month")
def my_goal(user: Viewer, db: DbSession, month: str | None = None) -> GoalRow:
    return _goals(db, [att.own_employee(user)], _month(month)).rows[0]


# ---------------------------------------------------------------- rules (SCOR-02)


def _rule_out(rule: scoring.Rule, created_at=None) -> RuleOut:
    return RuleOut(
        id=rule.id, effective_from=rule.effective_from if rule.effective_from != date.min else date(2026, 1, 1),
        weight_attendance=rule.weights["attendance"], weight_active=rule.weights["active"], weight_posture=rule.weights["posture"],
        weight_tasks=rule.weights["tasks"], band_excellent=rule.band_excellent, band_good=rule.band_good,
        band_needs_improvement=rule.band_needs_improvement, low_performer_below=rule.low_performer_below, goal_score=rule.goal_score,
        created_at=created_at,
    )


@router.get("/score-rules", response_model=list[RuleOut], summary="Score rules, newest first (the first is the current one or a future one)")
def list_rules(user: Viewer, db: DbSession) -> list[RuleOut]:
    rows = list(db.scalars(select(ScoreRule).order_by(ScoreRule.effective_from.desc())))
    if not rows:
        return [_rule_out(scoring.Rules(db).default)]
    return [_rule_out(scoring.Rule.of(r), r.created_at) for r in rows]


@router.post("/score-rules", response_model=RuleOut, status_code=status.HTTP_201_CREATED,
             summary="Set weights, bands, low-performer limit and goal from a date (replaces a rule of the same date)")
def save_rule(body: RuleIn, user: Admin, request: Request, db: DbSession) -> RuleOut:
    row = db.scalar(select(ScoreRule).where(ScoreRule.effective_from == body.effective_from))
    if row is None:
        row = ScoreRule(effective_from=body.effective_from)
        db.add(row)
    for field, value in body.model_dump().items():
        setattr(row, field, value)
    row.created_by_id = user.id
    db.flush()
    if body.effective_from <= att.today_local():  # keep the settings centre's weights the current ones
        current = scoring.Rules(db).on(att.today_local())
        company = svc.get(db)
        company.weight_attendance, company.weight_active = current.weights["attendance"], current.weights["active"]
        company.weight_posture, company.weight_tasks = current.weights["posture"], current.weights["tasks"]
    audit.record(db, "score_rule_saved", user=user, entity="score_rule", entity_id=row.id,
                 details={**body.model_dump(mode="json")}, request=request)
    db.commit()
    return _rule_out(scoring.Rule.of(row), row.created_at)


@router.delete("/score-rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove a rule")
def delete_rule(rule_id: uuid.UUID, user: Admin, request: Request, db: DbSession) -> None:
    row = db.get(ScoreRule, rule_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Rule not found.")
    audit.record(db, "score_rule_deleted", user=user, entity="score_rule", entity_id=row.id,
                 details={"effective_from": row.effective_from.isoformat()}, request=request)
    db.delete(row)
    db.commit()


@router.post("/scores/recalculate", response_model=RecalcOut, summary="Re-score a date range with the rules valid on each day")
def recalculate(body: RecalcIn, user: Admin, request: Request, db: DbSession) -> RecalcOut:
    employees = _employees(db, user, body.branch_id)
    count = scoring.recalculate(db, employees, body.start, body.end)
    audit.record(db, "scores_recalculated", user=user, entity="score",
                 details={"start": body.start.isoformat(), "end": body.end.isoformat(), "scores": count}, request=request)
    db.commit()
    return RecalcOut(scores=count, start=body.start, end=min(body.end, att.today_local()))
