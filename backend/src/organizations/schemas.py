from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator

from src.auth.schemas import UserOut


class OrganizationOut(BaseModel):
    id: UUID
    name: str
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OrganizationMembershipOut(BaseModel):
    organization: OrganizationOut
    user: UserOut
    status: str
    is_admin: bool

    model_config = ConfigDict(from_attributes=True)


class OrganizationGroupOut(BaseModel):
    id: UUID
    organization_id: UUID
    name: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GroupMembershipOut(BaseModel):
    group_id: UUID
    user: UserOut

    model_config = ConfigDict(from_attributes=True)


class RequestOrganizationRequest(BaseModel):
    """Request to join an existing organization, or request a brand-new one."""

    mode: Literal["new", "join"]
    name: str | None = None
    organization_id: UUID | None = None

    @model_validator(mode="after")
    def _check_required_fields(self):
        if self.mode == "new" and not self.name:
            raise ValueError("name is required when mode is 'new'")
        if self.mode == "join" and self.organization_id is None:
            raise ValueError("organization_id is required when mode is 'join'")
        return self


class CreateGroupRequest(BaseModel):
    name: str


class GroupMembersRequest(BaseModel):
    user_ids: list[UUID]
