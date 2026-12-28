import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.auth import BranchRef
from app.schemas.common import ORMModel
from app.schemas.employee import _check_phone


class RoleRef(ORMModel):
    id: uuid.UUID
    key: str
    name: str


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    role_key: str
    branch_id: uuid.UUID | None = None  # required for every role except Super Admin
    phone: str | None = None
    initial_password: str | None = Field(default=None, max_length=128, description="Temporary password. Leave empty and the server makes one.")

    _phone = field_validator("phone")(_check_phone)


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    email: EmailStr | None = None
    phone: str | None = None
    role_key: str | None = None
    branch_id: uuid.UUID | None = None

    _phone = field_validator("phone")(_check_phone)


class UserOut(ORMModel):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    avatar_url: str | None
    role: RoleRef
    branch: BranchRef | None
    is_active: bool
    has_password: bool = False  # False until the person has used the set-password link
    mfa_enabled: bool = False  # two-step sign-in is on
    activation_pending: bool = False  # waiting for the person to finish the activation link
    last_login_at: datetime | None
    employee_id: uuid.UUID | None = None
    employee_code: str | None = None
    created_at: datetime


class UserCreated(UserOut):
    email_sent: bool  # False when no email server is configured (the link is then only in the server log)
    temporary_password: str | None = None  # only when the server made it: shown once, give it to the person yourself


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    new_password: str = Field(min_length=1, max_length=128)


class ActivationStartRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    email: EmailStr
    temporary_password: str = Field(min_length=1, max_length=128)


class ActivationCompleteRequest(ActivationStartRequest):
    new_password: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=6, max_length=10, description="First 6-digit code from the authenticator app")


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)


class PhotoUpload(BaseModel):
    image: str = Field(max_length=500_000, description="data:image/png;base64,... (PNG, JPEG or WebP, at most 300 KB)")


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = None
    nickname: str | None = Field(default=None, max_length=30)

    _phone = field_validator("phone")(_check_phone)


class MonitoringNotice(BaseModel):
    text: str
    accepted_at: datetime | None
