"""Departments per branch (EMPL-04)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession, allowed_branch_ids, ensure_branch_access, require
from app.core.permissions import P
from app.models import Branch, Department, Employee, User
from app.schemas.organization import DepartmentCreate, DepartmentOut, DepartmentUpdate
from app.services import audit

router = APIRouter(prefix="/departments", tags=["Departments"])

CanView = Depends(require(P.BRANCHES_VIEW, P.BRANCHES_MANAGE, P.EMPLOYEES_VIEW, P.EMPLOYEES_MANAGE))
Editor = Annotated[User, Depends(require(P.BRANCHES_MANAGE, P.EMPLOYEES_MANAGE))]


def _out(db, dept: Department) -> DepartmentOut:
    out = DepartmentOut.model_validate(dept)
    out.employee_count = db.scalar(
        select(func.count()).select_from(Employee).where(Employee.department_id == dept.id, Employee.status != "inactive")
    ) or 0
    return out


@router.get("", response_model=list[DepartmentOut], dependencies=[CanView], summary="List departments")
def list_departments(user: CurrentUser, db: DbSession, branch_id: uuid.UUID | None = None) -> list[DepartmentOut]:
    query = select(Department).order_by(Department.name)
    allowed = allowed_branch_ids(user)
    if allowed is not None:
        query = query.where(Department.branch_id.in_(allowed))
    if branch_id:
        query = query.where(Department.branch_id == branch_id)
    return [_out(db, d) for d in db.scalars(query)]


@router.post("", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED, summary="Create a department")
def create_department(body: DepartmentCreate, user: Editor, request: Request, db: DbSession) -> DepartmentOut:
    if db.get(Branch, body.branch_id) is None:
        raise HTTPException(422, "Branch does not exist.")
    ensure_branch_access(user, body.branch_id)
    dept = Department(**body.model_dump())
    db.add(dept)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "This branch already has a department with that name.") from exc
    audit.record(db, "department_created", user=user, entity="department", entity_id=dept.id, details={"name": dept.name}, request=request)
    db.commit()
    return _out(db, dept)


@router.patch("/{department_id}", response_model=DepartmentOut, summary="Edit a department")
def update_department(department_id: uuid.UUID, body: DepartmentUpdate, user: Editor, request: Request, db: DbSession) -> DepartmentOut:
    dept = db.get(Department, department_id)
    if dept is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Department not found.")
    ensure_branch_access(user, dept.branch_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(dept, field, value)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "This branch already has a department with that name.") from exc
    audit.record(db, "department_updated", user=user, entity="department", entity_id=dept.id, request=request)
    db.commit()
    return _out(db, dept)


@router.delete("/{department_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete an empty department")
def delete_department(department_id: uuid.UUID, user: Editor, request: Request, db: DbSession) -> None:
    dept = db.get(Department, department_id)
    if dept is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Department not found.")
    ensure_branch_access(user, dept.branch_id)
    if db.scalar(select(func.count()).select_from(Employee).where(Employee.department_id == dept.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Move the employees out of this department before deleting it.")
    audit.record(db, "department_deleted", user=user, entity="department", entity_id=dept.id, details={"name": dept.name}, request=request)
    db.delete(dept)
    db.commit()
