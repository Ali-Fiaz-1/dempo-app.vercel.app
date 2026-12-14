"""Which employees a signed-in user may see: everyone, their own branch, or only themselves."""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.api.deps import allowed_branch_ids, user_scope
from app.core.permissions import Scope
from app.models import Employee, User


def limit_to_scope(query: Select, user: User) -> Select:
    """Add the visibility rule to a query that selects from Employee (or joins it)."""
    if user_scope(user) == Scope.SELF:
        return query.where(Employee.user_id == user.id)
    allowed = allowed_branch_ids(user)
    if allowed is not None:
        query = query.where(Employee.branch_id.in_(allowed))
    return query


def scoped_employees(user: User) -> Select:
    return limit_to_scope(select(Employee), user)


def employee_in_scope(db: Session, user: User, employee_id: uuid.UUID) -> Employee:
    employee = db.scalar(scoped_employees(user).where(Employee.id == employee_id))
    if employee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Employee not found.")
    return employee
