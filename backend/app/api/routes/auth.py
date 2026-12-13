from fastapi import APIRouter, Request, status

from app.api.deps import CurrentUser, DbSession
from app.models import User
from app.schemas.auth import LoginRequest, LoginResponse, MeOut, RefreshRequest, RoleOut, TokenPair
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


def to_me(user: User) -> MeOut:
    employee = user.employee
    return MeOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        avatar_url=user.avatar_url,
        role=RoleOut.model_validate(user.role),
        branch=user.branch,
        employee_id=employee.id if employee else None,
        employee_code=employee.employee_code if employee else None,
        monitoring_accepted_at=user.monitoring_accepted_at,
        last_login_at=user.last_login_at,
    )


@router.post("/login", response_model=LoginResponse, summary="Sign in with email and password (AUTH-02, AUTH-03)")
def login(body: LoginRequest, request: Request, db: DbSession) -> LoginResponse:
    user, tokens = auth_service.login(db, body.email, body.password, body.remember_me, request)
    return LoginResponse(**tokens.model_dump(), user=to_me(user))


@router.post("/refresh", response_model=TokenPair, summary="Get a new access token with a refresh token")
def refresh(body: RefreshRequest, db: DbSession) -> TokenPair:
    return auth_service.refresh(db, body.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Sign out (revokes the refresh token)")
def logout(body: RefreshRequest, request: Request, db: DbSession) -> None:
    auth_service.logout(db, body.refresh_token, request)


@router.get("/me", response_model=MeOut, summary="The signed-in user, role, permissions and branch")
def me(user: CurrentUser) -> MeOut:
    return to_me(user)
