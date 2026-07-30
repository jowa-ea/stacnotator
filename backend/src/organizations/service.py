from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.auth import service as auth_service
from src.auth.models import User
from src.organizations.models import (
    STATUS_APPROVED,
    STATUS_PENDING,
    STATUS_REJECTED,
    GroupUser,
    Organization,
    OrganizationGroup,
    OrganizationUser,
)

# ============================================================================
# Organization Requests & Approval
# ============================================================================


def request_new_organization(db: Session, user: User, name: str) -> OrganizationUser:
    """
    Request a brand-new organization.

    The requester becomes its first member, pending approval, with
    `is_admin=True` (reserved for future self-service delegation). Approving
    the organization also approves this membership in one step.
    """
    org = Organization(name=name, status=STATUS_PENDING, requested_by_user_id=user.id)
    db.add(org)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409, detail=f"An organization named '{name}' already exists"
        ) from None

    membership = OrganizationUser(
        user_id=user.id,
        organization_id=org.id,
        status=STATUS_PENDING,
        is_admin=True,
    )
    db.add(membership)
    db.commit()
    db.refresh(membership)
    return membership


def request_join_organization(db: Session, user: User, organization_id: UUID) -> OrganizationUser:
    """Request to join an already-approved organization."""
    org = db.get(Organization, organization_id)
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")
    if org.status != STATUS_APPROVED:
        raise HTTPException(status_code=400, detail="Organization is not yet approved")

    existing = db.get(OrganizationUser, (user.id, organization_id))
    if existing is not None:
        raise HTTPException(
            status_code=409,
            detail=f"You already have a {existing.status} request for this organization",
        )

    membership = OrganizationUser(
        user_id=user.id,
        organization_id=organization_id,
        status=STATUS_PENDING,
        is_admin=False,
    )
    db.add(membership)
    db.commit()
    db.refresh(membership)
    return membership


def _touch_review(row, admin: User, new_status: str) -> None:
    row.status = new_status
    row.reviewed_at = datetime.now(timezone.utc)
    row.reviewed_by_user_id = admin.id


def approve_organization(db: Session, org_id: UUID, admin: User) -> Organization:
    """
    Approve a pending organization, and the original requester's own
    membership in the same step, then grant that user platform access
    (reuses the existing `approved` role gate).
    """
    org = db.get(Organization, org_id)
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")
    if org.status != STATUS_PENDING:
        raise HTTPException(status_code=409, detail="Organization is not pending approval")

    _touch_review(org, admin, STATUS_APPROVED)

    membership = None
    if org.requested_by_user_id is not None:
        membership = db.get(OrganizationUser, (org.requested_by_user_id, org.id))
    if membership is not None:
        _touch_review(membership, admin, STATUS_APPROVED)

    db.commit()
    db.refresh(org)

    if org.requested_by_user_id is not None:
        auth_service.approve_user(db, org.requested_by_user_id)

    return org


def reject_organization(db: Session, org_id: UUID, admin: User) -> Organization:
    """Reject a pending organization request (and the requester's membership)."""
    org = db.get(Organization, org_id)
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")
    if org.status != STATUS_PENDING:
        raise HTTPException(status_code=409, detail="Organization is not pending approval")

    _touch_review(org, admin, STATUS_REJECTED)

    membership = None
    if org.requested_by_user_id is not None:
        membership = db.get(OrganizationUser, (org.requested_by_user_id, org.id))
    if membership is not None:
        _touch_review(membership, admin, STATUS_REJECTED)

    db.commit()
    db.refresh(org)
    return org


def approve_membership(db: Session, org_id: UUID, user_id: UUID, admin: User) -> OrganizationUser:
    """Approve a user's pending request to join an already-approved organization."""
    membership = db.get(OrganizationUser, (user_id, org_id))
    if membership is None:
        raise HTTPException(status_code=404, detail="Membership request not found")
    if membership.status != STATUS_PENDING:
        raise HTTPException(status_code=409, detail="Membership request is not pending")

    _touch_review(membership, admin, STATUS_APPROVED)
    db.commit()
    db.refresh(membership)

    auth_service.approve_user(db, user_id)

    return membership


def reject_membership(db: Session, org_id: UUID, user_id: UUID, admin: User) -> OrganizationUser:
    """Reject a user's pending request to join an organization."""
    membership = db.get(OrganizationUser, (user_id, org_id))
    if membership is None:
        raise HTTPException(status_code=404, detail="Membership request not found")
    if membership.status != STATUS_PENDING:
        raise HTTPException(status_code=409, detail="Membership request is not pending")

    _touch_review(membership, admin, STATUS_REJECTED)
    db.commit()
    db.refresh(membership)
    return membership


def list_approved_organizations(db: Session) -> list[Organization]:
    stmt = select(Organization).where(Organization.status == STATUS_APPROVED)
    return list(db.scalars(stmt).all())


def list_pending_organizations(db: Session) -> list[Organization]:
    stmt = select(Organization).where(Organization.status == STATUS_PENDING)
    return list(db.scalars(stmt).all())


def list_organization_members(
    db: Session, org_id: UUID, status: str | None = None
) -> list[OrganizationUser]:
    stmt = select(OrganizationUser).where(OrganizationUser.organization_id == org_id)
    if status is not None:
        stmt = stmt.where(OrganizationUser.status == status)
    return list(db.scalars(stmt).all())


def list_my_memberships(db: Session, user_id: UUID) -> list[OrganizationUser]:
    """List the current user's own organization membership requests (any status)."""
    stmt = select(OrganizationUser).where(OrganizationUser.user_id == user_id)
    return list(db.scalars(stmt).all())


# ============================================================================
# Groups (self-service within an already-approved organization)
# ============================================================================


def create_group(db: Session, org_id: UUID, name: str) -> OrganizationGroup:
    group = OrganizationGroup(organization_id=org_id, name=name)
    db.add(group)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=f"A group named '{name}' already exists in this organization",
        ) from None
    db.refresh(group)
    return group


def list_groups(db: Session, org_id: UUID) -> list[OrganizationGroup]:
    stmt = select(OrganizationGroup).where(OrganizationGroup.organization_id == org_id)
    return list(db.scalars(stmt).all())


def list_group_members(db: Session, group_id: UUID) -> list[GroupUser]:
    stmt = select(GroupUser).where(GroupUser.group_id == group_id)
    return list(db.scalars(stmt).all())


def add_group_members(db: Session, group_id: UUID, user_ids: list[UUID]) -> None:
    """
    Add members to a group. Every user_id must already be an *approved*
    member of the group's own organization - group membership never implies
    or grants organization membership.
    """
    group = db.get(OrganizationGroup, group_id)
    if group is None:
        raise HTTPException(status_code=404, detail="Group not found")

    approved_user_ids = set(
        db.scalars(
            select(OrganizationUser.user_id).where(
                OrganizationUser.organization_id == group.organization_id,
                OrganizationUser.status == STATUS_APPROVED,
                OrganizationUser.user_id.in_(user_ids),
            )
        ).all()
    )
    invalid = set(user_ids) - approved_user_ids
    if invalid:
        raise HTTPException(
            status_code=400,
            detail=(
                "Users must be approved members of this organization before joining a "
                f"group: {', '.join(str(uid) for uid in invalid)}"
            ),
        )

    already_members = set(
        db.scalars(
            select(GroupUser.user_id).where(
                GroupUser.group_id == group_id, GroupUser.user_id.in_(user_ids)
            )
        ).all()
    )
    db.add_all(
        GroupUser(group_id=group_id, user_id=uid)
        for uid in user_ids
        if uid not in already_members
    )
    db.commit()


def remove_group_member(db: Session, group_id: UUID, user_id: UUID) -> None:
    row = db.get(GroupUser, (group_id, user_id))
    if row is None:
        raise HTTPException(status_code=404, detail="User is not a member of this group")
    db.delete(row)
    db.commit()


# ============================================================================
# Allocation target resolution
#
# Used by campaigns.service to expand "add this whole organization / group"
# into a flat, de-duplicated list of user ids at the moment of allocation.
# ============================================================================


def resolve_member_user_ids(
    db: Session,
    *,
    user_ids: list[UUID] | None = None,
    organization_id: UUID | None = None,
    group_id: UUID | None = None,
) -> list[UUID]:
    ids: set[UUID] = set(user_ids or [])

    if organization_id is not None:
        ids |= set(
            db.scalars(
                select(OrganizationUser.user_id).where(
                    OrganizationUser.organization_id == organization_id,
                    OrganizationUser.status == STATUS_APPROVED,
                )
            ).all()
        )

    if group_id is not None:
        ids |= set(
            db.scalars(select(GroupUser.user_id).where(GroupUser.group_id == group_id)).all()
        )

    return list(ids)
