import uuid

from app.schemas.common import ORMModel, UtcDatetime
from app.schemas.leave import PersonRef


class DocumentOut(ORMModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    title: str
    filename: str
    content_type: str
    size_bytes: int
    uploaded_by: PersonRef | None
    created_at: UtcDatetime
