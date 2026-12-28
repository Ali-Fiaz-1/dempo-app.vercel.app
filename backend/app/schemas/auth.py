import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMModel


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    remember_me: bool = False


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # seconds until the access token expires


class RoleOut(ORMModel):
    id: uuid.UUID
    key: str
    name: str
    description: str | None = None
    scope: str
    permissions: list[str]
    is_system: bool


class BranchRef(ORMModel):
    id: uuid.UUID
    name: str
    city: str


class MeOut(ORMModel):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None = None
    nickname: str | None = None
    avatar_url: str | None = None
    role: RoleOut
    branch: BranchRef | None = None
    employee_id: uuid.UUID | None = None
    employee_code: str | None = None
    monitoring_accepted_at: datetime | None = None
    last_login_at: datetime | None = None
    mfa_enabled: bool = False


class LoginResponse(TokenPair):
    user: MeOut


class MfaChallenge(BaseModel):
    """The password was right but this account has two-step sign-in: send the code with mfa_token to /auth/mfa/login."""

    mfa_required: bool = True
    mfa_token: str


class MfaLoginRequest(BaseModel):
    mfa_token: str
    code: str = Field(min_length=4, max_length=20)
    remember_me: bool = False


class MfaSetupOut(BaseModel):
    secret: str
    otpauth_uri: str


class MfaCodeIn(BaseModel):
    code: str = Field(min_length=4, max_length=20)


class MfaDisableIn(BaseModel):
    password: str = Field(min_length=1, max_length=128)
    code: str = Field(min_length=4, max_length=20)


class MfaRecoveryOut(BaseModel):
    recovery_codes: list[str]


class ActivationSetupOut(MfaSetupOut):
    full_name: str


class ActivationDone(LoginResponse):
    recovery_codes: list[str]
