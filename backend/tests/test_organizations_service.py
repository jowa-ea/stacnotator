"""Tests for organizations service layer (organizations/service.py)."""

from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from src.organizations.models import (
    STATUS_APPROVED,
    STATUS_PENDING,
    STATUS_REJECTED,
    Organization,
    OrganizationUser,
)
from src.organizations.service import (
    add_group_members,
    approve_membership,
    approve_organization,
    create_group,
    list_my_memberships,
    reject_membership,
    reject_organization,
    remove_group_member,
    request_join_organization,
    request_new_organization,
    resolve_member_user_ids,
)


def _mock_db():
    db = MagicMock()
    db.scalars.return_value.all.return_value = []
    return db


def _stub_scalars(db, results_in_order):
    """Make db.scalars(...).all() return each list in order across calls."""
    calls = {"i": 0}

    def _side_effect(*_args, **_kwargs):
        chain = MagicMock()
        i = calls["i"]
        calls["i"] += 1
        chain.all.return_value = results_in_order[i] if i < len(results_in_order) else []
        return chain

    db.scalars.side_effect = _side_effect


class TestRequestNewOrganization:
    def test_creates_pending_org_and_admin_membership(self):
        db = _mock_db()
        user = MagicMock(id=uuid4())

        membership = request_new_organization(db, user, "Kenya Training")

        assert db.add.call_count == 2  # org, then membership
        org_arg = db.add.call_args_list[0][0][0]
        membership_arg = db.add.call_args_list[1][0][0]
        assert isinstance(org_arg, Organization)
        assert org_arg.name == "Kenya Training"
        assert org_arg.status == STATUS_PENDING
        assert org_arg.requested_by_user_id == user.id
        assert isinstance(membership_arg, OrganizationUser)
        assert membership_arg.status == STATUS_PENDING
        assert membership_arg.is_admin is True
        db.commit.assert_called_once()

    def test_duplicate_name_raises_409(self):
        db = _mock_db()
        db.flush.side_effect = IntegrityError("stmt", "params", Exception("dup"))
        user = MagicMock(id=uuid4())

        with pytest.raises(HTTPException) as exc_info:
            request_new_organization(db, user, "Kenya Training")

        assert exc_info.value.status_code == 409
        db.rollback.assert_called_once()


class TestRequestJoinOrganization:
    def test_org_not_found_raises_404(self):
        db = _mock_db()
        db.get.return_value = None
        user = MagicMock(id=uuid4())

        with pytest.raises(HTTPException) as exc_info:
            request_join_organization(db, user, uuid4())
        assert exc_info.value.status_code == 404

    def test_org_not_approved_raises_400(self):
        db = _mock_db()
        org = MagicMock(status=STATUS_PENDING)
        db.get.return_value = org
        user = MagicMock(id=uuid4())

        with pytest.raises(HTTPException) as exc_info:
            request_join_organization(db, user, uuid4())
        assert exc_info.value.status_code == 400

    def test_existing_request_raises_409(self):
        db = _mock_db()
        org = MagicMock(status=STATUS_APPROVED)
        existing_membership = MagicMock(status=STATUS_PENDING)
        db.get.side_effect = [org, existing_membership]
        user = MagicMock(id=uuid4())

        with pytest.raises(HTTPException) as exc_info:
            request_join_organization(db, user, uuid4())
        assert exc_info.value.status_code == 409

    def test_creates_pending_membership(self):
        db = _mock_db()
        org = MagicMock(status=STATUS_APPROVED)
        db.get.side_effect = [org, None]
        user = MagicMock(id=uuid4())
        org_id = uuid4()

        membership = request_join_organization(db, user, org_id)

        db.add.assert_called_once()
        added = db.add.call_args[0][0]
        assert added.user_id == user.id
        assert added.organization_id == org_id
        assert added.status == STATUS_PENDING
        assert added.is_admin is False
        db.commit.assert_called_once()


class TestApproveOrganization:
    def test_not_found_raises_404(self):
        db = _mock_db()
        db.get.return_value = None
        with pytest.raises(HTTPException) as exc_info:
            approve_organization(db, uuid4(), MagicMock(id=uuid4()))
        assert exc_info.value.status_code == 404

    def test_not_pending_raises_409(self):
        db = _mock_db()
        db.get.return_value = MagicMock(status=STATUS_APPROVED)
        with pytest.raises(HTTPException) as exc_info:
            approve_organization(db, uuid4(), MagicMock(id=uuid4()))
        assert exc_info.value.status_code == 409

    @patch("src.organizations.service.auth_service.approve_user")
    def test_approves_org_and_requester_membership_and_grants_platform_access(
        self, mock_approve_user
    ):
        db = _mock_db()
        requester_id = uuid4()
        org = MagicMock(status=STATUS_PENDING, requested_by_user_id=requester_id)
        membership = MagicMock(status=STATUS_PENDING)
        db.get.side_effect = [org, membership]
        admin = MagicMock(id=uuid4())

        result = approve_organization(db, uuid4(), admin)

        assert result is org
        assert org.status == STATUS_APPROVED
        assert membership.status == STATUS_APPROVED
        mock_approve_user.assert_called_once_with(db, requester_id)


class TestRejectOrganization:
    @patch("src.organizations.service.auth_service.approve_user")
    def test_rejects_org_and_membership_without_granting_access(self, mock_approve_user):
        db = _mock_db()
        requester_id = uuid4()
        org = MagicMock(status=STATUS_PENDING, requested_by_user_id=requester_id)
        membership = MagicMock(status=STATUS_PENDING)
        db.get.side_effect = [org, membership]
        admin = MagicMock(id=uuid4())

        result = reject_organization(db, uuid4(), admin)

        assert result is org
        assert org.status == STATUS_REJECTED
        assert membership.status == STATUS_REJECTED
        mock_approve_user.assert_not_called()


class TestApproveRejectMembership:
    def test_approve_not_found_raises_404(self):
        db = _mock_db()
        db.get.return_value = None
        with pytest.raises(HTTPException) as exc_info:
            approve_membership(db, uuid4(), uuid4(), MagicMock(id=uuid4()))
        assert exc_info.value.status_code == 404

    def test_approve_not_pending_raises_409(self):
        db = _mock_db()
        db.get.return_value = MagicMock(status=STATUS_APPROVED)
        with pytest.raises(HTTPException) as exc_info:
            approve_membership(db, uuid4(), uuid4(), MagicMock(id=uuid4()))
        assert exc_info.value.status_code == 409

    @patch("src.organizations.service.auth_service.approve_user")
    def test_approve_grants_platform_access(self, mock_approve_user):
        db = _mock_db()
        membership = MagicMock(status=STATUS_PENDING)
        db.get.return_value = membership
        admin = MagicMock(id=uuid4())
        user_id = uuid4()

        result = approve_membership(db, uuid4(), user_id, admin)

        assert result is membership
        assert membership.status == STATUS_APPROVED
        mock_approve_user.assert_called_once_with(db, user_id)

    @patch("src.organizations.service.auth_service.approve_user")
    def test_reject_does_not_grant_access(self, mock_approve_user):
        db = _mock_db()
        membership = MagicMock(status=STATUS_PENDING)
        db.get.return_value = membership
        admin = MagicMock(id=uuid4())

        result = reject_membership(db, uuid4(), uuid4(), admin)

        assert result is membership
        assert membership.status == STATUS_REJECTED
        mock_approve_user.assert_not_called()


class TestCreateGroup:
    def test_duplicate_name_in_org_raises_409(self):
        db = _mock_db()
        db.commit.side_effect = IntegrityError("stmt", "params", Exception("dup"))

        with pytest.raises(HTTPException) as exc_info:
            create_group(db, uuid4(), "Group 1")

        assert exc_info.value.status_code == 409
        db.rollback.assert_called_once()

    def test_creates_group(self):
        db = _mock_db()
        org_id = uuid4()

        group = create_group(db, org_id, "Group 1")

        assert group.organization_id == org_id
        assert group.name == "Group 1"
        db.commit.assert_called_once()


class TestAddGroupMembers:
    def test_group_not_found_raises_404(self):
        db = _mock_db()
        db.get.return_value = None
        with pytest.raises(HTTPException) as exc_info:
            add_group_members(db, uuid4(), [uuid4()])
        assert exc_info.value.status_code == 404

    def test_non_org_member_raises_400(self):
        db = _mock_db()
        org_id = uuid4()
        group = MagicMock(organization_id=org_id)
        db.get.return_value = group
        u1, u2 = uuid4(), uuid4()
        # Only u1 is an approved org member; u2 is not.
        _stub_scalars(db, [[u1]])

        with pytest.raises(HTTPException) as exc_info:
            add_group_members(db, uuid4(), [u1, u2])
        assert exc_info.value.status_code == 400
        assert str(u2) in exc_info.value.detail

    def test_adds_only_new_members(self):
        db = _mock_db()
        group = MagicMock(organization_id=uuid4())
        db.get.return_value = group
        u1, u2 = uuid4(), uuid4()
        # Both approved org members; u1 is already in the group.
        _stub_scalars(db, [[u1, u2], [u1]])

        add_group_members(db, uuid4(), [u1, u2])

        db.add_all.assert_called_once()
        added = list(db.add_all.call_args[0][0])
        assert {m.user_id for m in added} == {u2}
        db.commit.assert_called_once()


class TestRemoveGroupMember:
    def test_not_a_member_raises_404(self):
        db = _mock_db()
        db.get.return_value = None
        with pytest.raises(HTTPException) as exc_info:
            remove_group_member(db, uuid4(), uuid4())
        assert exc_info.value.status_code == 404

    def test_removes_member(self):
        db = _mock_db()
        row = MagicMock()
        db.get.return_value = row

        remove_group_member(db, uuid4(), uuid4())

        db.delete.assert_called_once_with(row)
        db.commit.assert_called_once()


class TestListMyMemberships:
    def test_returns_users_own_memberships(self):
        db = _mock_db()
        user_id = uuid4()
        memberships = [MagicMock(), MagicMock()]
        _stub_scalars(db, [memberships])

        result = list_my_memberships(db, user_id)

        assert result == memberships


class TestResolveMemberUserIds:
    def test_plain_user_ids_only_no_db_calls(self):
        db = _mock_db()
        u1, u2 = uuid4(), uuid4()

        result = resolve_member_user_ids(db, user_ids=[u1, u2])

        assert set(result) == {u1, u2}
        db.scalars.assert_not_called()

    def test_organization_id_expands_to_approved_members(self):
        db = _mock_db()
        u1, u2 = uuid4(), uuid4()
        _stub_scalars(db, [[u1, u2]])

        result = resolve_member_user_ids(db, organization_id=uuid4())

        assert set(result) == {u1, u2}

    def test_group_id_expands_to_group_members(self):
        db = _mock_db()
        u1 = uuid4()
        _stub_scalars(db, [[u1]])

        result = resolve_member_user_ids(db, group_id=uuid4())

        assert set(result) == {u1}

    def test_dedupes_across_sources(self):
        db = _mock_db()
        u1, u2, u3 = uuid4(), uuid4(), uuid4()
        _stub_scalars(db, [[u1, u2], [u2, u3]])

        result = resolve_member_user_ids(
            db, user_ids=[u1], organization_id=uuid4(), group_id=uuid4()
        )

        assert set(result) == {u1, u2, u3}
