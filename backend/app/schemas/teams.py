import uuid

from pydantic import BaseModel, Field


class TeamPerson(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str | None = None


class TeamMemberOut(BaseModel):
    employee_id: uuid.UUID
    full_name: str
    employee_code: str | None = None
    position: str | None = None


class TeamOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    branch_id: uuid.UUID
    branch_name: str
    lead: TeamPerson | None
    is_active: bool
    member_count: int
    members: list[TeamMemberOut]


class TeamCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    branch_id: uuid.UUID
    lead_user_id: uuid.UUID | None = None
    member_ids: list[uuid.UUID] = Field(default_factory=list, description="Employee ids")


class TeamUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    lead_user_id: uuid.UUID | None = None
    is_active: bool | None = None
    member_ids: list[uuid.UUID] | None = Field(default=None, description="Replaces the whole member list")


class LeadChoice(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    role_name: str
