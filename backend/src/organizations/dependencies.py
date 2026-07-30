from uuid import UUID

from fastapi import Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.auth.dependencies import require_approved_user
from src.auth.models import User
from src.auth.service import is_admin
from src.database import get_db
from src.organizations.models import STATUS_APPROVED, Organization, OrganizationUser


def require_organization_member(
    organization_id: UUID = Path(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_approved_user),
) -> Organization:
    """
    Verify user is an approved member of an organization (or a platform admin).

    Used to gate group management (create/add/remove group members): any
    approved member of an org may manage its groups, not just platform admins.

    Args:
        organization_id: ID of the organization to check membership for
        db: Database session
        user: Authenticated and approved user

    Returns:
        Organization object if membership is granted

    Raises:
        HTTPException: 404 if organization not found, 403 if not a member
    """
    org = db.get(Organization, organization_id)
    if org is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Organization not found",
        )

    is_member = (
        db.execute(
            select(OrganizationUser).where(
                OrganizationUser.organization_id == organization_id,
                OrganizationUser.user_id == user.id,
                OrganizationUser.status == STATUS_APPROVED,
            )
        ).scalar_one_or_none()
        is not None
    ) or is_admin(db, user.id)

    if not is_member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not a member of this organization",
        )

    return org
