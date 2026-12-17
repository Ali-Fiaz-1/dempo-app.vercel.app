import re
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import ORMModel

Gender = Literal["male", "female", "other"]
EmployeeStatus = Literal["active", "inactive", "on_leave"]

PHONE_RE = re.compile(r"^\+?[0-9][0-9\s-]{6,18}$")


def normalise_cnic(value: str | None) -> str | None:
    """Accept 3520212345671 or 35202-1234567-1 and store as 35202-1234567-1."""
    if value is None or value == "":
        return None
    digits = re.sub(r"\D", "", value)
    if len(digits) != 13:
        raise ValueError("CNIC must have 13 digits.")
    return f"{digits[:5]}-{digits[5:12]}-{digits[12]}"


def _check_phone(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    if not PHONE_RE.match(value):
        raise ValueError("Phone number is not valid.")
    return value


class EmployeeBase(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str | None = None
    gender: Gender | None = None
    date_of_birth: date | None = None
    cnic: str | None = None
    address: str | None = None
    branch_id: uuid.UUID
    department_id: uuid.UUID | None = None
    shift_id: uuid.UUID | None = None
    position: str | None = Field(default=None, max_length=100)
    joining_date: date | None = None
    status: EmployeeStatus = "active"
    photo_url: str | None = Field(default=None, max_length=500)
    monthly_salary: Decimal | None = Field(default=None, ge=0, le=100_000_000)

    _cnic = field_validator("cnic")(normalise_cnic)
    _phone = field_validator("phone")(_check_phone)


class EmployeeCreate(EmployeeBase):
    pass


class EmployeeUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None
    phone: str | None = None
    gender: Gender | None = None
    date_of_birth: date | None = None
    cnic: str | None = None
    address: str | None = None
    branch_id: uuid.UUID | None = None
    department_id: uuid.UUID | None = None
    shift_id: uuid.UUID | None = None
    position: str | None = Field(default=None, max_length=100)
    joining_date: date | None = None
    status: EmployeeStatus | None = None
    photo_url: str | None = Field(default=None, max_length=500)
    monthly_salary: Decimal | None = Field(default=None, ge=0, le=100_000_000)

    _cnic = field_validator("cnic")(normalise_cnic)
    _phone = field_validator("phone")(_check_phone)


class NamedRef(ORMModel):
    id: uuid.UUID
    name: str


class EmployeeListItem(ORMModel):
    id: uuid.UUID
    employee_code: str
    full_name: str
    email: str
    phone: str | None
    position: str | None
    status: EmployeeStatus
    photo_url: str | None
    branch: NamedRef
    department: NamedRef | None
    shift: NamedRef | None = None
    joining_date: date | None


class EmployeeOut(EmployeeListItem):
    gender: Gender | None
    date_of_birth: date | None
    cnic: str | None = None  # decrypted for users allowed to see it, masked otherwise
    address: str | None
    monthly_salary: Decimal | None = None  # only HR and the Super Admin see it here; the person sees theirs in My Wallet
    user_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
