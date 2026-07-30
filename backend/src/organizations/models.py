import uuid
from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    TIMESTAMP,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.database import Base

STATUS_PENDING = "pending"
STATUS_APPROVED = "approved"
STATUS_REJECTED = "rejected"
STATUSES = (STATUS_PENDING, STATUS_APPROVED, STATUS_REJECTED)


class Organization(Base):
    """
    An organization (e.g. "Kenya Training") that users belong to.

    Requesting a brand-new organization and requesting to join an existing one
    both create an `OrganizationUser` row; `status` here gates whether the org
    itself is allowed to exist at all, independent of any individual member's
    own `OrganizationUser.status`.
    """

    __tablename__ = "organizations"
    __table_args__ = (
        UniqueConstraint("name", name="organizations_name_uniq"),
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in STATUSES)})",
            name="organizations_status_check",
        ),
        {"schema": "auth"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, server_default=STATUS_PENDING, nullable=False)

    requested_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("auth.users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.current_timestamp(),
        nullable=False,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    reviewed_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("auth.users.id", ondelete="SET NULL"), nullable=True
    )

    members = relationship(
        "OrganizationUser",
        cascade="all, delete-orphan",
        foreign_keys="OrganizationUser.organization_id",
        back_populates="organization",
    )
    groups = relationship("OrganizationGroup", cascade="all, delete-orphan")


class OrganizationUser(Base):
    """
    A user's request for / membership in an organization.

    `status` tracks this specific request independent of `Organization.status` -
    a user only has effective access once both are 'approved'.
    """

    __tablename__ = "organization_users"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in STATUSES)})",
            name="organization_users_status_check",
        ),
        {"schema": "auth"},
    )

    # Composite primary key
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("auth.users.id", ondelete="CASCADE"), primary_key=True
    )
    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("auth.organizations.id", ondelete="CASCADE"), primary_key=True
    )

    status: Mapped[str] = mapped_column(Text, server_default=STATUS_PENDING, nullable=False)
    is_admin: Mapped[bool] = mapped_column(Boolean, server_default="false", nullable=False)

    requested_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.current_timestamp(),
        nullable=False,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True), nullable=True)
    reviewed_by_user_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("auth.users.id", ondelete="SET NULL"), nullable=True
    )

    user = relationship("User", foreign_keys=[user_id])
    organization = relationship(
        "Organization", foreign_keys=[organization_id], back_populates="members"
    )


class OrganizationGroup(Base):
    """A named subset of an organization's members (e.g. "Kenya Training Group 1")."""

    __tablename__ = "organization_groups"
    __table_args__ = (
        UniqueConstraint("organization_id", "name", name="organization_groups_org_name_uniq"),
        {"schema": "auth"},
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[UUID] = mapped_column(
        ForeignKey("auth.organizations.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.current_timestamp(),
        nullable=False,
    )

    members = relationship("GroupUser", cascade="all, delete-orphan")


class GroupUser(Base):
    """Association table linking users to organization groups."""

    __tablename__ = "group_users"
    __table_args__ = ({"schema": "auth"},)

    # Composite primary key
    group_id: Mapped[UUID] = mapped_column(
        ForeignKey("auth.organization_groups.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("auth.users.id", ondelete="CASCADE"), primary_key=True
    )

    added_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.current_timestamp(),
        nullable=False,
    )

    user = relationship("User")
