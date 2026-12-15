import ipaddress
import uuid
from datetime import datetime, time
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMModel

BranchStatus = Literal["active", "inactive"]


def _check_networks(values: list[str] | None) -> list[str] | None:
    if values is None:
        return None
    out = []
    for raw in values:
        try:
            out.append(str(ipaddress.ip_network(raw.strip(), strict=False)))
        except ValueError as exc:
            raise ValueError(f"'{raw}' is not an IP address or range (example: 203.0.113.0/24).") from exc
    return out


def _check_days(days: list[int] | None) -> list[int] | None:
    if days is None:
        return None
    if any(d < 0 or d > 6 for d in days):
        raise ValueError("Working days must be numbers 0 (Monday) to 6 (Sunday).")
    return sorted(set(days))


FaceMode = Literal["button", "face_or_button", "face"]


class BranchBase(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    code: str = Field(min_length=2, max_length=10, pattern=r"^[A-Za-z0-9-]+$")
    city: str = Field(min_length=2, max_length=80)
    address: str | None = None
    phone: str | None = Field(default=None, max_length=30)
    manager_id: uuid.UUID | None = None
    work_start: time = time(9, 0)
    work_end: time = time(18, 0)
    working_days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5])
    office_networks: list[str] = Field(default_factory=list)
    face_mode: FaceMode = "button"

    _days = field_validator("working_days")(_check_days)
    _nets = field_validator("office_networks")(_check_networks)


class BranchCreate(BranchBase):
    pass


class BranchUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    code: str | None = Field(default=None, min_length=2, max_length=10, pattern=r"^[A-Za-z0-9-]+$")
    city: str | None = Field(default=None, min_length=2, max_length=80)
    address: str | None = None
    phone: str | None = Field(default=None, max_length=30)
    manager_id: uuid.UUID | None = None
    work_start: time | None = None
    work_end: time | None = None
    working_days: list[int] | None = None
    office_networks: list[str] | None = None
    face_mode: FaceMode | None = None

    _days = field_validator("working_days")(_check_days)
    _nets = field_validator("office_networks")(_check_networks)


class ManagerRef(ORMModel):
    id: uuid.UUID
    full_name: str
    email: str


class BranchOut(ORMModel):
    id: uuid.UUID
    name: str
    code: str
    city: str
    address: str | None
    phone: str | None
    status: BranchStatus
    manager: ManagerRef | None
    work_start: time
    work_end: time
    working_days: list[int]
    office_networks: list[str] = []
    face_mode: FaceMode = "button"
    employee_count: int = 0
    department_count: int = 0
    created_at: datetime


class DepartmentCreate(BaseModel):
    branch_id: uuid.UUID
    name: str = Field(min_length=2, max_length=100)
    head_name: str | None = Field(default=None, max_length=150)
    description: str | None = None


class DepartmentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    head_name: str | None = Field(default=None, max_length=150)
    description: str | None = None


class DepartmentOut(ORMModel):
    id: uuid.UUID
    branch_id: uuid.UUID
    name: str
    head_name: str | None
    description: str | None
    employee_count: int = 0
