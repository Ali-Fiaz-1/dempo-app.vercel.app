from fastapi import APIRouter, Request, status

from app.api.deps import CurrentUser, DbSession
from app.core.timeutil import utcnow
from app.models import User
from app.schemas.auth import LoginRequest, LoginResponse, MeOut, RefreshRequest, RoleOut, TokenPair
from app.schemas.common import Message
from app.schemas.users import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    MonitoringNotice,
    PhotoUpload,
    ProfileUpdate,
    ResetPasswordRequest,
)
from app.services import account_service, audit, auth_service, company_settings, photos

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


@router.patch("/me", response_model=MeOut, summary="Edit my name, phone and photo (AUTH-06)")
def update_me(body: ProfileUpdate, user: CurrentUser, request: Request, db: DbSession) -> MeOut:
    changes = body.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(user, field, value)
    employee = user.employee
    if employee:  # the linked employee record shows the same name, phone and photo
        for field, target in (("full_name", "full_name"), ("phone", "phone")):
            if field in changes:
                setattr(employee, target, changes[field])
    audit.record(db, "profile_updated", user=user, entity="user", entity_id=user.id, details={"fields": sorted(changes)}, request=request)
    db.commit()
    db.refresh(user)
    return to_me(user)


@router.put("/me/photo", response_model=MeOut, summary="Set my photo (AUTH-06)")
def set_my_photo(body: PhotoUpload, user: CurrentUser, request: Request, db: DbSession) -> MeOut:
    url = photos.store(db, body.image, user.avatar_url)
    user.avatar_url = url
    if user.employee:  # the linked employee record shows the same photo
        user.employee.photo_url = url
    audit.record(db, "photo_updated", user=user, entity="user", entity_id=user.id, request=request)
    db.commit()
    db.refresh(user)
    return to_me(user)


@router.delete("/me/photo", response_model=MeOut, summary="Remove my photo (AUTH-06)")
def remove_my_photo(user: CurrentUser, request: Request, db: DbSession) -> MeOut:
    photos.discard(db, user.avatar_url)
    user.avatar_url = None
    if user.employee:
        user.employee.photo_url = None
    audit.record(db, "photo_removed", user=user, entity="user", entity_id=user.id, request=request)
    db.commit()
    db.refresh(user)
    return to_me(user)


@router.post("/change-password", response_model=TokenPair, summary="Change my password; needs the current one (AUTH-06)")
def change_password(body: ChangePasswordRequest, user: CurrentUser, request: Request, db: DbSession) -> TokenPair:
    return account_service.change_password(db, user, body.current_password, body.new_password, request)


@router.post("/forgot-password", response_model=Message, summary="Email a password-reset link (AUTH-05)")
def forgot_password(body: ForgotPasswordRequest, request: Request, db: DbSession) -> Message:
    account_service.forgot_password(db, body.email, request)
    return Message(detail="If an account with this email exists, a reset link has been sent.")


@router.post("/reset-password", response_model=Message, summary="Set a new password with an emailed link (AUTH-01, AUTH-05)")
def reset_password(body: ResetPasswordRequest, request: Request, db: DbSession) -> Message:
    """Also used for the first password of a new account. The link works once and expires."""
    account_service.reset_password(db, body.token, body.new_password, request)
    return Message(detail="Your password has been set. You can sign in now.")


@router.get("/monitoring-notice", response_model=MonitoringNotice, summary="The monitoring notice and whether I accepted it (AUTH-11)")
def monitoring_notice(user: CurrentUser, db: DbSession) -> MonitoringNotice:
    return MonitoringNotice(text=company_settings.notice_text(db), accepted_at=user.monitoring_accepted_at)


@router.post("/accept-monitoring-notice", response_model=MonitoringNotice, summary="Accept the monitoring notice (AUTH-11)")
def accept_monitoring_notice(user: CurrentUser, request: Request, db: DbSession) -> MonitoringNotice:
    """No camera result is recorded for an employee until this has been accepted."""
    if user.monitoring_accepted_at is None:
        user.monitoring_accepted_at = utcnow()
        audit.record(db, "monitoring_notice_accepted", user=user, request=request)
        db.commit()
    return MonitoringNotice(text=company_settings.notice_text(db), accepted_at=user.monitoring_accepted_at)
