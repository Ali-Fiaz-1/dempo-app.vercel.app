from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.auth import RoleOut

ScopeName = Literal["all", "branch", "team", "self"]


class RoleDetail(RoleOut):
    user_count: int = 0


class RoleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    scope: ScopeName = "self"
    permissions: list[str] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    scope: ScopeName | None = None
    permissions: list[str] | None = None


class PermissionGroup(BaseModel):
    area: str
    permissions: list[str]
