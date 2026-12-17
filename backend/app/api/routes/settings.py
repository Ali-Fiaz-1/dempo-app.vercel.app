"""Settings centre and setup wizard (Part 2.6): company profile, branding, score weights (D5), data retention (NFR-05)
and the monitoring notice wording (AUTH-11)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select

from app.api.deps import CurrentUser, DbSession, require
from app.core.config import settings as server_settings
from app.core.permissions import P
from app.core.timeutil import utcnow
from app.models import Branch, Department, Employee, Holiday, Shift, User
from app.schemas.settings import Branding, SettingsOut, SettingsUpdate, SetupStatus, SetupStep
from app.services import audit, scoring
from app.services import company_settings as svc

router = APIRouter(prefix="/settings", tags=["Settings"])

Admin = Annotated[User, Depends(require(P.SETTINGS_MANAGE))]


def _out(db) -> SettingsOut:
    out = SettingsOut.model_validate(svc.get(db))
    out.default_monitoring_notice = server_settings.monitoring_notice_text
    return out


@router.get("/branding", response_model=Branding, summary="Company name, logo and colour for the sign-in page (no sign-in needed)")
def branding(db: DbSession) -> Branding:
    row = svc.get(db)
    return Branding(company_name=row.company_name, logo_data_url=row.logo_data_url, brand_color=row.brand_color)


@router.get("", response_model=SettingsOut, summary="Company settings")
def get_settings(user: CurrentUser, db: DbSession) -> SettingsOut:
    return _out(db)


@router.patch("", response_model=SettingsOut, summary="Change company settings (Super Admin)")
def update_settings(body: SettingsUpdate, user: Admin, request: Request, db: DbSession) -> SettingsOut:
    row = svc.get(db)
    changes = body.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(row, field, value)
    details = {"fields": sorted(changes)}
    if "weight_attendance" in changes:
        details["weights"] = svc.weights(db)
        scoring.set_weights_from_today(db, details["weights"], user.id)  # SCOR-02: new scores only; history needs Recalculate
    audit.record(db, "settings_updated", user=user, entity="settings", details=details, request=request)
    db.commit()
    return _out(db)


def _status(db) -> SetupStatus:
    def count(model, *where) -> int:
        return db.scalar(select(func.count()).select_from(model).where(*where)) or 0

    row = svc.get(db)
    steps = [
        SetupStep(key="company", title="Company profile", done=row.company_name != "DEMPO" or row.logo_data_url is not None, count=1),
        SetupStep(key="branches", title="Branches", done=count(Branch) > 0, count=count(Branch)),
        SetupStep(key="departments", title="Departments", done=count(Department) > 0, count=count(Department)),
        SetupStep(key="shifts", title="Shifts", done=count(Shift) > 0, count=count(Shift)),
        SetupStep(key="holidays", title="Holidays", done=count(Holiday) > 0, count=count(Holiday)),
        SetupStep(key="employees", title="Employees", done=count(Employee) > 0, count=count(Employee)),
    ]
    return SetupStatus(completed=row.setup_completed_at is not None, steps=steps)


@router.get("/setup", response_model=SetupStatus, summary="Setup wizard checklist")
def setup_status(user: Admin, db: DbSession) -> SetupStatus:
    return _status(db)


@router.post("/setup/complete", response_model=SetupStatus, summary="Mark the setup wizard as finished")
def complete_setup(user: Admin, request: Request, db: DbSession) -> SetupStatus:
    row = svc.get(db)
    if row.setup_completed_at is None:
        row.setup_completed_at = utcnow()
        audit.record(db, "setup_completed", user=user, entity="settings", request=request)
        db.commit()
    return _status(db)
