import uuid

from app.schemas.common import ORMModel, UtcDatetime


class AlertOut(ORMModel):
    id: uuid.UUID
    kind: str
    kind_label: str
    severity: str
    title: str
    body: str | None
    employee_id: uuid.UUID | None
    employee_name: str | None
    branch_id: uuid.UUID | None
    branch_name: str | None
    link: str | None
    triggered_at: UtcDatetime
    acknowledged_at: UtcDatetime | None
    acknowledged_by_name: str | None
    can_acknowledge: bool


class AlertSummary(ORMModel):
    open: int
    critical_open: int
    by_kind: dict[str, int]
