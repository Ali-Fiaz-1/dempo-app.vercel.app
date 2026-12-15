"""The one company settings row. Created with defaults the first time it is read."""

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings as server_settings
from app.models import CompanySettings

SETTINGS_ID = uuid.UUID(int=1)  # fixed id: two first reads at once cannot create two rows


def get(db: Session) -> CompanySettings:
    row = db.get(CompanySettings, SETTINGS_ID)
    if row is not None:
        return row
    row = CompanySettings(id=SETTINGS_ID)
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return db.get(CompanySettings, SETTINGS_ID)  # type: ignore[return-value]
    db.refresh(row)
    return row


def notice_text(db: Session) -> str:
    """AUTH-11: the client's wording if set, otherwise the default text."""
    custom = get(db).monitoring_notice_text
    return custom.strip() if custom and custom.strip() else server_settings.monitoring_notice_text


def weights(db: Session) -> dict[str, int]:
    row = get(db)
    return {"attendance": row.weight_attendance, "active": row.weight_active, "posture": row.weight_posture, "tasks": row.weight_tasks}
