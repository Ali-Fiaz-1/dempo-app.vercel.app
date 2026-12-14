import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ORMModel, UtcDatetime

LeaveType = Literal["annual", "sick", "casual"]
LeaveStatus = Literal["pending", "approved", "rejected", "cancelled"]


class LeaveRequestCreate(BaseModel):
    leave_type: LeaveType
    start_date: date
    end_date: date
    reason: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _order(self):
        if self.end_date < self.start_date:
            raise ValueError("The end date must not be before the start date.")
        return self


class LeaveDecision(BaseModel):
    comment: str | None = Field(default=None, max_length=300)


class PersonRef(ORMModel):
    id: uuid.UUID
    full_name: str


class EmployeeRef(ORMModel):
    id: uuid.UUID
    employee_code: str
    full_name: str


class LeaveRequestOut(ORMModel):
    id: uuid.UUID
    employee: EmployeeRef
    leave_type: LeaveType
    start_date: date
    end_date: date
    days: int
    reason: str | None
    status: LeaveStatus
    decided_by: PersonRef | None
    decided_at: UtcDatetime | None
    decision_comment: str | None
    created_at: UtcDatetime


class LeaveBalanceItem(BaseModel):
    leave_type: LeaveType
    quota: int
    used: int  # approved days in the year
    pending: int  # days in requests waiting for a decision
    remaining: int  # quota - used - pending


class LeaveBalanceOut(BaseModel):
    employee_id: uuid.UUID
    year: int
    balances: list[LeaveBalanceItem]


class LeavePolicyItem(BaseModel):
    leave_type: LeaveType
    yearly_days: int = Field(ge=0, le=366)


class LeavePolicyUpdate(BaseModel):
    policies: list[LeavePolicyItem]
