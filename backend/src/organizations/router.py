from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from src.auth.dependencies import require_admin, require_authenticated_user
from src.auth.models import User
from src.database import get_db
from src.organizations import service
from src.organizations.dependencies import require_organization_member
from src.organizations.models import Organization
from src.organizations.schemas import (
    CreateGroupRequest,
    GroupMembersRequest,
    GroupMembershipOut,
    OrganizationGroupOut,
    OrganizationMembershipOut,
    OrganizationOut,
    RequestOrganizationRequest,
)
from src.utils import FunctionNameOperationIdRoute

router = APIRouter(
    prefix="/organizations",
    tags=["Organizations"],
    route_class=FunctionNameOperationIdRoute,
)


# ============================================================================
# Requests & Approval (platform admin only)
# ============================================================================


@router.post("/request", response_model=OrganizationMembershipOut, status_code=201)
def request_organization(
    body: RequestOrganizationRequest,
    user: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
):
    """Request to join an existing organization, or request a brand-new one."""
    if body.mode == "new":
        return service.request_new_organization(db, user, body.name)
    return service.request_join_organization(db, user, body.organization_id)


@router.get("", response_model=list[OrganizationOut])
def list_organizations(
    _: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
):
    """List approved organizations (for the join-picker and campaign allocation pickers)."""
    return service.list_approved_organizations(db)


@router.get("/pending", response_model=list[OrganizationOut])
def list_pending_organizations(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List organizations awaiting approval (admin only)."""
    return service.list_pending_organizations(db)


@router.get("/mine", response_model=list[OrganizationMembershipOut])
def list_my_memberships(
    user: User = Depends(require_authenticated_user),
    db: Session = Depends(get_db),
):
    """
    List the current user's own organization membership request(s), any
    status. Used by onboarding to decide whether to show the join/request
    screen or a pending/rejected status screen - works pre-approval.
    """
    return service.list_my_memberships(db, user.id)


@router.post("/{organization_id}/approve", response_model=OrganizationOut)
def approve_organization(
    organization_id: UUID,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Approve a pending organization request (admin only)."""
    return service.approve_organization(db, organization_id, admin)


@router.post("/{organization_id}/reject", response_model=OrganizationOut)
def reject_organization(
    organization_id: UUID,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Reject a pending organization request (admin only)."""
    return service.reject_organization(db, organization_id, admin)


@router.get("/{organization_id}/members", response_model=list[OrganizationMembershipOut])
def list_organization_members(
    organization_id: UUID,
    status_filter: str | None = Query(None, alias="status"),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """List an organization's members, optionally filtered by status (admin only)."""
    return service.list_organization_members(db, organization_id, status=status_filter)


@router.post(
    "/{organization_id}/members/{user_id}/approve", response_model=OrganizationMembershipOut
)
def approve_membership(
    organization_id: UUID,
    user_id: UUID,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Approve a user's request to join an organization (admin only)."""
    return service.approve_membership(db, organization_id, user_id, admin)


@router.post(
    "/{organization_id}/members/{user_id}/reject", response_model=OrganizationMembershipOut
)
def reject_membership(
    organization_id: UUID,
    user_id: UUID,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Reject a user's request to join an organization (admin only)."""
    return service.reject_membership(db, organization_id, user_id, admin)


# ============================================================================
# Groups (self-service: any approved org member, not admin-only)
# ============================================================================


@router.post("/{organization_id}/groups", response_model=OrganizationGroupOut, status_code=201)
def create_group(
    organization_id: UUID,
    body: CreateGroupRequest,
    _: Organization = Depends(require_organization_member),
    db: Session = Depends(get_db),
):
    """Create a user group within an organization (any approved member)."""
    return service.create_group(db, organization_id, body.name)


@router.get("/{organization_id}/groups", response_model=list[OrganizationGroupOut])
def list_groups(
    organization_id: UUID,
    _: Organization = Depends(require_organization_member),
    db: Session = Depends(get_db),
):
    """List an organization's user groups (any approved member)."""
    return service.list_groups(db, organization_id)


@router.get(
    "/{organization_id}/groups/{group_id}/members", response_model=list[GroupMembershipOut]
)
def list_group_members(
    organization_id: UUID,
    group_id: UUID,
    _: Organization = Depends(require_organization_member),
    db: Session = Depends(get_db),
):
    """List a group's members (any approved org member)."""
    return service.list_group_members(db, group_id)


@router.post("/{organization_id}/groups/{group_id}/members", status_code=204)
def add_group_members(
    organization_id: UUID,
    group_id: UUID,
    body: GroupMembersRequest,
    _: Organization = Depends(require_organization_member),
    db: Session = Depends(get_db),
):
    """
    Add members to a user group (any approved org member).

    Members must already be approved members of the same organization -
    group membership never grants or implies organization membership.
    """
    service.add_group_members(db, group_id, body.user_ids)


@router.delete("/{organization_id}/groups/{group_id}/members/{user_id}", status_code=204)
def remove_group_member(
    organization_id: UUID,
    group_id: UUID,
    user_id: UUID,
    _: Organization = Depends(require_organization_member),
    db: Session = Depends(get_db),
):
    """Remove a member from a user group (any approved org member)."""
    service.remove_group_member(db, group_id, user_id)
