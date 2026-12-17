"""Employees (EMPL-01, EMPL-02). Profile tabs, documents and user accounts follow in Phase 2."""

import re
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession, allowed_branch_ids, ensure_branch_access, has_permission, require, user_scope
from app.core.permissions import P, Scope
from app.core.security import decrypt_value, encrypt_value
from app.models import Branch, Department, Employee, Shift, User
from app.schemas.common import Page
from app.schemas.employee import EmployeeCreate, EmployeeListItem, EmployeeOut, EmployeeUpdate
from app.schemas.users import PhotoUpload
from app.services import attendance_service as att
from app.services import audit, photos, privacy

router = APIRouter(prefix="/employees", tags=["Employees"])

CanView = Depends(require(P.EMPLOYEES_VIEW, P.EMPLOYEES_MANAGE, P.ATTENDANCE_SELF))
Editor = Annotated[User, Depends(require(P.EMPLOYEES_MANAGE))]

CODE_RE = re.compile(r"^EMP(\d+)$")
PAGE_SIZES = (10, 25, 50)  # EMPL-01
UNPROCESSABLE = 422


def next_employee_code(db: Session) -> str:
    numbers = [int(m.group(1)) for code in db.scalars(select(Employee.employee_code)) if (m := CODE_RE.match(code))]
    return f"EMP{(max(numbers, default=0) + 1):03d}"


def _mask_cnic(cnic: str | None) -> str | None:
    if not cnic:
        return None
    return f"{cnic[:5]}-*******-{cnic[-1]}"


def _to_out(employee: Employee, viewer: User) -> EmployeeOut:
    out = EmployeeOut.model_validate(employee)
    cnic = decrypt_value(employee.cnic_encrypted)
    can_see = has_permission(viewer, P.EMPLOYEES_MANAGE) or employee.user_id == viewer.id
    out.cnic = cnic if can_see else _mask_cnic(cnic)
    if not has_permission(viewer, P.EMPLOYEES_MANAGE):
        out.monthly_salary = None
    return out


def _scoped_query(user: User):
    query = select(Employee)
    if user_scope(user) == Scope.SELF:
        return query.where(Employee.user_id == user.id)
    allowed = allowed_branch_ids(user)
    if allowed is not None:
        query = query.where(Employee.branch_id.in_(allowed))
    return query


def _get_visible(db: Session, user: User, employee_id: uuid.UUID) -> Employee:
    employee = db.scalar(_scoped_query(user).where(Employee.id == employee_id))
    if employee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Employee not found.")
    return employee


def _check_branch_and_department(
    db: Session, branch_id: uuid.UUID, department_id: uuid.UUID | None, *, new_assignment: bool, shift_id: uuid.UUID | None = None
) -> None:
    branch = db.get(Branch, branch_id)
    if branch is None:
        raise HTTPException(422, "Branch does not exist.")
    if new_assignment and branch.status != "active":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This branch is deactivated and cannot receive new employees.")
    if department_id is not None:
        dept = db.get(Department, department_id)
        if dept is None or dept.branch_id != branch_id:
            raise HTTPException(422, "Department does not belong to the selected branch.")
    if shift_id is not None:
        shift = db.get(Shift, shift_id)
        if shift is None or shift.branch_id != branch_id:
            raise HTTPException(422, "Shift does not belong to the selected branch.")


def _email_taken(db: Session, email: str, exclude_id: uuid.UUID | None = None) -> bool:
    query = select(Employee.id).where(func.lower(Employee.email) == email.lower())
    if exclude_id:
        query = query.where(Employee.id != exclude_id)
    return db.scalar(query) is not None


@router.get("", response_model=Page[EmployeeListItem], dependencies=[CanView], summary="Employee list with search, filters and pagination")
def list_employees(
    user: CurrentUser,
    db: DbSession,
    search: Annotated[str | None, Query(description="Name, employee ID or email")] = None,
    branch_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    status_filter: Annotated[Literal["active", "inactive", "on_leave"] | None, Query(alias="status")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(description="10, 25 or 50")] = 10,
) -> Page[EmployeeListItem]:
    if page_size not in PAGE_SIZES:
        raise HTTPException(UNPROCESSABLE, "page_size must be 10, 25 or 50.")
    query = _scoped_query(user)
    if search:
        like = f"%{search.strip()}%"
        query = query.where(or_(Employee.full_name.ilike(like), Employee.employee_code.ilike(like), Employee.email.ilike(like)))
    if branch_id:
        query = query.where(Employee.branch_id == branch_id)
    if department_id:
        query = query.where(Employee.department_id == department_id)
    if status_filter:
        query = query.where(Employee.status == status_filter)

    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    rows = db.scalars(query.order_by(Employee.employee_code).offset((page - 1) * page_size).limit(page_size)).unique()
    return Page(items=[EmployeeListItem.model_validate(e) for e in rows], total=total, page=page, page_size=page_size)


@router.post("", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED, summary="Add an employee")
def create_employee(body: EmployeeCreate, user: Editor, request: Request, db: DbSession) -> EmployeeOut:
    ensure_branch_access(user, body.branch_id)
    _check_branch_and_department(db, body.branch_id, body.department_id, new_assignment=True, shift_id=body.shift_id)
    email = body.email.lower()
    if _email_taken(db, email):
        raise HTTPException(status.HTTP_409_CONFLICT, "An employee with this email already exists.")

    data = body.model_dump(exclude={"cnic", "email"})
    employee = Employee(**data, email=email, cnic_encrypted=encrypt_value(body.cnic), employee_code=next_employee_code(db))
    db.add(employee)
    db.flush()
    audit.record(
        db, "employee_created", user=user, entity="employee", entity_id=employee.id,
        details={"code": employee.employee_code, "name": employee.full_name}, request=request,
    )
    db.commit()
    db.refresh(employee)
    return _to_out(employee, user)


@router.get("/{employee_id}", response_model=EmployeeOut, dependencies=[CanView], summary="Employee detail")
def get_employee(employee_id: uuid.UUID, user: CurrentUser, db: DbSession) -> EmployeeOut:
    return _to_out(_get_visible(db, user, employee_id), user)


@router.put("/{employee_id}/photo", response_model=EmployeeOut, summary="Set an employee's photo (EMPL-02)")
def set_employee_photo(employee_id: uuid.UUID, body: PhotoUpload, user: Editor, request: Request, db: DbSession) -> EmployeeOut:
    employee = _get_visible(db, user, employee_id)
    url = photos.store(db, body.image, employee.photo_url)
    employee.photo_url = url
    if employee.user:  # the person's own account shows the same photo
        employee.user.avatar_url = url
    audit.record(db, "photo_updated", user=user, entity="employee", entity_id=employee.id, request=request)
    db.commit()
    db.refresh(employee)
    return _to_out(employee, user)


@router.delete("/{employee_id}/photo", response_model=EmployeeOut, summary="Remove an employee's photo (EMPL-02)")
def remove_employee_photo(employee_id: uuid.UUID, user: Editor, request: Request, db: DbSession) -> EmployeeOut:
    employee = _get_visible(db, user, employee_id)
    photos.discard(db, employee.photo_url)
    employee.photo_url = None
    if employee.user:
        employee.user.avatar_url = None
    audit.record(db, "photo_removed", user=user, entity="employee", entity_id=employee.id, request=request)
    db.commit()
    db.refresh(employee)
    return _to_out(employee, user)


@router.get("/{employee_id}/data-export", summary="Download everything held about this employee (JSON)")
def export_employee_data(employee_id: uuid.UUID, user: Editor, request: Request, db: DbSession) -> Response:
    employee = _get_visible(db, user, employee_id)
    audit.record(db, "employee_data_exported", user=user, entity="employee", entity_id=employee.id, request=request)
    db.commit()
    name = f"dempo-data-{employee.employee_code}-{att.today_local().isoformat()}.json"
    return Response(privacy.to_json(privacy.export_employee(db, employee)), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


class EraseConfirm(BaseModel):
    confirm_code: str  # the employee code, typed to confirm


@router.post("/{employee_id}/erase", response_model=EmployeeOut, summary="Erase a deactivated employee's personal data (cannot be undone)")
def erase_employee(employee_id: uuid.UUID, body: EraseConfirm, user: Editor, request: Request, db: DbSession) -> EmployeeOut:
    employee = _get_visible(db, user, employee_id)
    if body.confirm_code.strip().upper() != employee.employee_code.upper():
        raise HTTPException(422, "Type the employee code to confirm.")
    privacy.erase_employee(db, employee, user, request)
    db.commit()
    db.refresh(employee)
    return _to_out(employee, user)


@router.patch("/{employee_id}", response_model=EmployeeOut, summary="Edit an employee (also used to deactivate)")
def update_employee(employee_id: uuid.UUID, body: EmployeeUpdate, user: Editor, request: Request, db: DbSession) -> EmployeeOut:
    employee = _get_visible(db, user, employee_id)
    changes = body.model_dump(exclude_unset=True)

    branch_id = changes.get("branch_id", employee.branch_id)
    if "branch_id" in changes:
        ensure_branch_access(user, branch_id)
    if "branch_id" in changes or "department_id" in changes or "shift_id" in changes:
        department_id = changes.get("department_id", employee.department_id)
        shift_id = changes.get("shift_id", employee.shift_id)
        if "branch_id" in changes and "shift_id" not in changes and employee.shift and employee.shift.branch_id != branch_id:
            shift_id = changes["shift_id"] = None  # a shift belongs to one branch, so moving branch clears it
        _check_branch_and_department(db, branch_id, department_id, new_assignment=branch_id != employee.branch_id, shift_id=shift_id)
    if "email" in changes and changes["email"]:
        changes["email"] = changes["email"].lower()
        if _email_taken(db, changes["email"], exclude_id=employee.id):
            raise HTTPException(status.HTTP_409_CONFLICT, "An employee with this email already exists.")
    if "cnic" in changes:
        employee.cnic_encrypted = encrypt_value(changes.pop("cnic"))
        changes["cnic"] = "***"  # only for the audit field list

    for field, value in changes.items():
        if field != "cnic":
            setattr(employee, field, value)
    action = "employee_deactivated" if changes.get("status") == "inactive" else "employee_updated"
    audit.record(db, action, user=user, entity="employee", entity_id=employee.id, details={"fields": sorted(changes)}, request=request)
    db.commit()
    db.refresh(employee)
    return _to_out(employee, user)
