import uuid

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import ORMModel


class _Limits(BaseModel):
    max_neck_deg: float = Field(30, ge=5, le=80, description="Forward neck inclination limit, degrees")
    max_torso_lean_deg: float = Field(20, ge=5, le=80, description="Torso lean from vertical, degrees")
    max_shoulder_tilt_deg: float = Field(10, ge=2, le=45, description="Shoulder tilt from horizontal, degrees")
    movement_limit: float = Field(0.03, ge=0.001, le=0.5, description="Movement limit, shoulder widths per frame")
    idle_after_minutes: int = Field(3, ge=1, le=60)
    inactive_after_minutes: int = Field(15, ge=2, le=240)


def _clean_positions(value: list[str] | None) -> list[str] | None:
    if value is None:
        return None
    seen, out = set(), []
    for item in value:
        text = " ".join(item.split())[:100]
        if text and text.casefold() not in seen:
            seen.add(text.casefold())
            out.append(text)
    return out


class ProfileCreate(_Limits):
    name: str = Field(min_length=2, max_length=60)
    description: str | None = Field(None, max_length=500)
    positions: list[str] = Field(default_factory=list, max_length=100)
    department_ids: list[uuid.UUID] = Field(default_factory=list, max_length=500)

    _positions = field_validator("positions")(classmethod(lambda cls, v: _clean_positions(v)))

    @model_validator(mode="after")
    def _order(self):
        if self.inactive_after_minutes <= self.idle_after_minutes:
            raise ValueError("Inactive must come after Idle (more minutes).")
        return self


class ProfileUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=60)
    description: str | None = Field(None, max_length=500)
    is_default: bool | None = Field(None, description="true makes this the default profile; the old default stops being it")
    max_neck_deg: float | None = Field(None, ge=5, le=80)
    max_torso_lean_deg: float | None = Field(None, ge=5, le=80)
    max_shoulder_tilt_deg: float | None = Field(None, ge=2, le=45)
    movement_limit: float | None = Field(None, ge=0.001, le=0.5)
    idle_after_minutes: int | None = Field(None, ge=1, le=60)
    inactive_after_minutes: int | None = Field(None, ge=2, le=240)
    positions: list[str] | None = Field(None, max_length=100)
    department_ids: list[uuid.UUID] | None = Field(None, max_length=500, description="the departments that use this profile (replaces the list)")

    _positions = field_validator("positions")(classmethod(lambda cls, v: _clean_positions(v)))


class ProfileOut(ORMModel):
    id: uuid.UUID
    name: str
    description: str | None
    is_default: bool
    max_neck_deg: float
    max_torso_lean_deg: float
    max_shoulder_tilt_deg: float
    movement_limit: float
    idle_after_minutes: int
    inactive_after_minutes: int
    positions: list[str]
    department_ids: list[uuid.UUID] = []
    employee_count: int = Field(0, description="active employees this profile applies to")


class ProfileOptions(BaseModel):
    positions: list[str]
    departments: list[dict]
