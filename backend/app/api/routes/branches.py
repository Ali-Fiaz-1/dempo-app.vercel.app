"""Branches (BRCH-01, BRCH-02, BRCH-03)."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, allowed_branch_ids, ensure_branch_access, require
from app.core.permissions import P
from app.models import Branch, Department, Employee, User
from app.schemas.organization import BranchCreate, BranchOut, BranchUpdate
from app.services import audit

router = APIRouter(prefix="/branches", tags=["Branches"])

CanView = Depends(require(P.BRANCHES_VIEW, P.BRANCHES_MANAGE))
Manager = Annotated[User, Depends(require(P.BRANCHES_MANAGE))]


def _counts(db: Session, branch_ids: list[uuid.UUID]) -> tuple[dict, dict]:
    if not branch_ids:
        return {}, {}
    emp = dict(
        db.execute(
            select(Employee.branch_id, func.count())
            .where(Employee.branch_id.in_(branch_ids), Employee.status != "inactive")
            .group_by(Employee.branch_id)
        ).all()
    )
    dep = dict(
        db.execute(
            select(Department.branch_id, func.count()).where(Department.branch_id.in_(branch_ids)).group_by(Department.branch_id)
        ).all()
    )
    return emp, dep


def _out(branch: Branch, emp: dict, dep: dict) -> BranchOut:
    out = BranchOut.model_validate(branch)
    out.employee_count = emp.get(branch.id, 0)
    out.department_count = dep.get(branch.id, 0)
    return out


def _get(db: Session, branch_id: uuid.UUID) -> Branch:
    branch = db.get(Branch, branch_id)
    if branch is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Branch not found.")
    return branch


def _check_manager(db: Session, manager_id: uuid.UUID | None) -> None:
    if manager_id is not None and db.get(User, manager_id) is None:
        raise HTTPException(422, "Selected manager does not exist.")


@router.get("", response_model=list[BranchOut], dependencies=[CanView], summary="List branches the user may see")
def list_branches(
    user: CurrentUser,
    db: DbSession,
    search: str | None = None,
    status_filter: Annotated[Literal["active", "inactive"] | None, Query(alias="status")] = None,
) -> list[BranchOut]:
    query = select(Branch).order_by(Branch.name)
    allowed = allowed_branch_ids(user)
    if allowed is not None:
        query = query.where(Branch.id.in_(allowed))
    if status_filter:
        query = query.where(Branch.status == status_filter)
    if search:
        like = f"%{search.strip()}%"
        query = query.where(or_(Branch.name.ilike(like), Branch.city.ilike(like), Branch.code.ilike(like)))
    branches = list(db.scalars(query).unique())
    emp, dep = _counts(db, [b.id for b in branches])
    return [_out(b, emp, dep) for b in branches]


@router.post("", response_model=BranchOut, status_code=status.HTTP_201_CREATED, summary="Create a branch")
def create_branch(body: BranchCreate, user: Manager, request: Request, db: DbSession) -> BranchOut:
    _check_manager(db, body.manager_id)
    branch = Branch(**body.model_dump())
    branch.code = branch.code.upper()
    db.add(branch)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "A branch with this name or code already exists.") from exc
    audit.record(db, "branch_created", user=user, entity="branch", entity_id=branch.id, details={"name": branch.name}, request=request)
    db.commit()
    return _out(branch, {}, {})


@router.get("/{branch_id}", response_model=BranchOut, dependencies=[CanView], summary="Branch detail")
def get_branch(branch_id: uuid.UUID, user: CurrentUser, db: DbSession) -> BranchOut:
    branch = _get(db, branch_id)
    ensure_branch_access(user, branch.id)
    emp, dep = _counts(db, [branch.id])
    return _out(branch, emp, dep)


@router.patch("/{branch_id}", response_model=BranchOut, summary="Edit a branch")
def update_branch(branch_id: uuid.UUID, body: BranchUpdate, user: Manager, request: Request, db: DbSession) -> BranchOut:
    branch = _get(db, branch_id)
    changes = body.model_dump(exclude_unset=True)
    if "manager_id" in changes:
        _check_manager(db, changes["manager_id"])
    if "code" in changes and changes["code"]:
        changes["code"] = changes["code"].upper()
    for field, value in changes.items():
        setattr(branch, field, value)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "A branch with this name or code already exists.") from exc
    audit.record(
        db, "branch_updated", user=user, entity="branch", entity_id=branch.id, details={"fields": sorted(changes)}, request=request
    )
    db.commit()
    emp, dep = _counts(db, [branch.id])
    return _out(branch, emp, dep)


def _set_status(branch_id: uuid.UUID, new_status: str, user: User, request: Request, db: Session) -> BranchOut:
    branch = _get(db, branch_id)
    branch.status = new_status
    action = "branch_activated" if new_status == "active" else "branch_deactivated"
    audit.record(db, action, user=user, entity="branch", entity_id=branch.id, request=request)
    db.commit()
    emp, dep = _counts(db, [branch.id])
    return _out(branch, emp, dep)


@router.post("/{branch_id}/deactivate", response_model=BranchOut, summary="Deactivate a branch")
def deactivate_branch(branch_id: uuid.UUID, user: Manager, request: Request, db: DbSession) -> BranchOut:
    return _set_status(branch_id, "inactive", user, request, db)


@router.post("/{branch_id}/activate", response_model=BranchOut, summary="Reactivate a branch")
def activate_branch(branch_id: uuid.UUID, user: Manager, request: Request, db: DbSession) -> BranchOut:
    return _set_status(branch_id, "active", user, request, db)


@router.delete("/{branch_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a branch with no employees")
def delete_branch(branch_id: uuid.UUID, user: Manager, request: Request, db: DbSession) -> None:
    branch = _get(db, branch_id)
    has_employees = db.scalar(select(func.count()).select_from(Employee).where(Employee.branch_id == branch.id))
    if has_employees:
        raise HTTPException(status.HTTP_409_CONFLICT, "This branch has employees. Deactivate it instead of deleting it.")
    audit.record(db, "branch_deleted", user=user, entity="branch", entity_id=branch.id, details={"name": branch.name}, request=request)
    db.delete(branch)
    db.commit()
