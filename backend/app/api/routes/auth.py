from fastapi import APIRouter, HTTPException, Request, Response, status

from app.api.deps import CurrentUser, DbSession
from app.core.timeutil import utcnow
from app.models import User
from app.schemas.auth import (
    ActivationDone,
    ActivationSetupOut,
    LoginRequest,
    LoginResponse,
    MeOut,
    MfaChallenge,
    MfaCodeIn,
    MfaDisableIn,
    MfaLoginRequest,
    MfaRecoveryOut,
    MfaSetupOut,
    RefreshRequest,
    RoleOut,
    TokenPair,
)
from app.schemas.common import Message
from app.schemas.users import (
    ActivationCompleteRequest,
    ActivationStartRequest,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    MonitoringNotice,
    PhotoUpload,
    ProfileUpdate,
    ResetPasswordRequest,
)
from app.services import account_service, audit, auth_service, company_settings, mfa_service, photos, privacy

router = APIRouter(prefix="/auth", tags=["Authentication"])


def to_me(user: User) -> MeOut:
    employee = user.employee
    return MeOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        nickname=user.nickname,
        avatar_url=user.avatar_url,
        role=RoleOut.model_validate(user.role),
        branch=user.branch,
        employee_id=employee.id if employee else None,
        employee_code=employee.employee_code if employee else None,
        monitoring_accepted_at=user.monitoring_accepted_at,
        last_login_at=user.last_login_at,
        mfa_enabled=user.totp_enabled_at is not None,
    )


@router.post("/login", response_model=LoginResponse | MfaChallenge, summary="Sign in with email and password (AUTH-02, AUTH-03)")
def login(body: LoginRequest, request: Request, db: DbSession) -> LoginResponse | MfaChallenge:
    user, tokens = auth_service.login(db, body.email, body.password, body.remember_me, request)
    if tokens is None:  # two-step sign-in is on: the code comes next
        return MfaChallenge(mfa_token=mfa_service.make_token(user))
    return LoginResponse(**tokens.model_dump(), user=to_me(user))


@router.post("/activate/start", response_model=ActivationSetupOut, summary="Activation link, step 1: check the details, get the authenticator key")
def activate_start(body: ActivationStartRequest, request: Request, db: DbSession) -> ActivationSetupOut:
    return ActivationSetupOut(**account_service.activation_start(db, body.token, body.email, body.temporary_password, request))


@router.post("/activate/complete", response_model=ActivationDone, summary="Activation link, step 2: own password and first authenticator code")
def activate_complete(body: ActivationCompleteRequest, request: Request, db: DbSession) -> ActivationDone:
    user, codes, pair = account_service.activation_complete(
        db, body.token, body.email, body.temporary_password, body.new_password, body.code, request
    )
    return ActivationDone(**pair.model_dump(), user=to_me(user), recovery_codes=codes)


@router.post("/mfa/login", response_model=LoginResponse, summary="Second step of sign-in: the 6-digit code or a recovery code")
def mfa_login(body: MfaLoginRequest, request: Request, db: DbSession) -> LoginResponse:
    user = mfa_service.user_for_token(db, body.mfa_token)
    mfa_service.verify_login_code(db, user, body.code, request)
    tokens = auth_service.complete_login(db, user, body.remember_me, request, second_step=True)
    return LoginResponse(**tokens.model_dump(), user=to_me(user))


@router.post("/mfa/setup", response_model=MfaSetupOut, summary="Start two-step sign-in: get the key for the authenticator app")
def mfa_setup(user: CurrentUser, db: DbSession) -> MfaSetupOut:
    return MfaSetupOut(**mfa_service.begin_setup(db, user))


@router.post("/mfa/enable", response_model=MfaRecoveryOut, summary="Turn two-step sign-in on with a first code; returns the recovery codes once")
def mfa_enable(body: MfaCodeIn, user: CurrentUser, request: Request, db: DbSession) -> MfaRecoveryOut:
    return MfaRecoveryOut(recovery_codes=mfa_service.enable(db, user, body.code, request))


@router.post("/mfa/disable", response_model=MeOut, summary="Turn two-step sign-in off (needs the password and a code)")
def mfa_disable(body: MfaDisableIn, user: CurrentUser, request: Request, db: DbSession) -> MeOut:
    mfa_service.disable(db, user, body.password, body.code, request)
    db.refresh(user)
    return to_me(user)


@router.post("/refresh", response_model=TokenPair, summary="Get a new access token with a refresh token")
def refresh(body: RefreshRequest, db: DbSession) -> TokenPair:
    return auth_service.refresh(db, body.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Sign out (revokes the refresh token)")
def logout(body: RefreshRequest, request: Request, db: DbSession) -> None:
    auth_service.logout(db, body.refresh_token, request)


@router.get("/me", response_model=MeOut, summary="The signed-in user, role, permissions and branch")
def me(user: CurrentUser) -> MeOut:
    return to_me(user)


@router.get("/me/data", summary="Download everything DEMPO holds about me (JSON)")
def my_data(user: CurrentUser, request: Request, db: DbSession) -> Response:
    if user.employee is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "You have no employee record.")
    audit.record(db, "employee_data_exported", user=user, entity="employee", entity_id=user.employee.id, details={"self": True}, request=request)
    db.commit()
    name = f"dempo-my-data-{user.employee.employee_code}.json"
    return Response(privacy.to_json(privacy.export_employee(db, user.employee)), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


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
