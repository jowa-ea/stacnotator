"""Tests for organization membership dependency (organizations/dependencies.py)."""

from unittest.mock import MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from src.organizations.dependencies import require_organization_member


def _build_db(org_result, membership_result):
    """Build a mock db where db.get() returns org_result, then
    db.execute().scalar_one_or_none() returns membership_result."""
    db = MagicMock()
    db.get.return_value = org_result

    chain = MagicMock()
    chain.scalar_one_or_none.return_value = membership_result
    db.execute.return_value = chain
    return db


class TestRequireOrganizationMember:
    @patch("src.organizations.dependencies.is_admin", return_value=False)
    def test_org_not_found_raises_404(self, _mock_admin):
        db = _build_db(None, None)
        user = MagicMock(id=uuid4())

        with pytest.raises(HTTPException) as exc_info:
            require_organization_member(organization_id=uuid4(), db=db, user=user)
        assert exc_info.value.status_code == 404

    @patch("src.organizations.dependencies.is_admin", return_value=False)
    def test_non_member_raises_403(self, _mock_admin):
        org = MagicMock()
        db = _build_db(org, None)
        user = MagicMock(id=uuid4())

        with pytest.raises(HTTPException) as exc_info:
            require_organization_member(organization_id=uuid4(), db=db, user=user)
        assert exc_info.value.status_code == 403

    @patch("src.organizations.dependencies.is_admin", return_value=False)
    def test_approved_member_gets_access(self, _mock_admin):
        org = MagicMock()
        membership = MagicMock()
        db = _build_db(org, membership)
        user = MagicMock(id=uuid4())

        result = require_organization_member(organization_id=uuid4(), db=db, user=user)
        assert result is org

    @patch("src.organizations.dependencies.is_admin", return_value=True)
    def test_platform_admin_bypasses_membership(self, _mock_admin):
        org = MagicMock()
        db = _build_db(org, None)
        user = MagicMock(id=uuid4())

        result = require_organization_member(organization_id=uuid4(), db=db, user=user)
        assert result is org
