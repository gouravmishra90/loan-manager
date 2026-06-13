"""
Unit tests for portfolio_service.update_portfolio_metadata.

Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 5.10, 8.2, 8.3
"""

import os
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import pytest
from datetime import date
from decimal import Decimal

from sqlalchemy import text

from backend.data_access.db import engine
from backend.data_access.init_db import init_db
from backend.data_access import borrower_repo, portfolio_event_repo, portfolio_amort_repo
from backend.business_logic.portfolio_service import (
    update_portfolio_metadata,
    PortfolioMetadataDTO,
)


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    """Initialize the in-memory database once for this module."""
    init_db()


@pytest.fixture()
def session():
    """Provide a session that rolls back after each test."""
    with engine.connect() as conn:
        yield conn
        conn.rollback()


@pytest.fixture()
def borrower(session):
    """Create a test borrower with portfolio fields."""
    # Insert a user for created_by FK
    session.execute(text(
        "INSERT OR IGNORE INTO users (user_id, username, password_hash, role) "
        "VALUES (1, 'testuser', 'hash', 'ADMIN')"
    ))
    # Insert a borrower
    session.execute(text(
        "INSERT INTO borrowers (borrower_name, email, phone, address, "
        "portfolio_interest_rate, portfolio_start_date, portfolio_end_date, "
        "portfolio_status, outstanding_principal) "
        "VALUES ('Test Borrower', 'test@example.com', '1234567890', '123 Street', "
        "6.5, '2024-01-01', '2025-01-01', 'Active', 10000.00)"
    ))
    row = session.execute(text("SELECT last_insert_rowid()")).scalar()
    session.commit()
    return row


class TestRoleValidation:
    """Tests for role-based access control."""

    def test_rejects_unauthorized_role(self, session, borrower):
        """Non-PORTFOLIO_MANAGER/ADMIN role raises PermissionError."""
        payload = PortfolioMetadataDTO(borrower_name="New Name")
        with pytest.raises(PermissionError, match="Insufficient permissions"):
            update_portfolio_metadata(session, borrower, 1, "VIEWER", payload)

    def test_allows_portfolio_manager_role(self, session, borrower):
        """PORTFOLIO_MANAGER role is allowed."""
        payload = PortfolioMetadataDTO(borrower_name="Updated Name")
        result = update_portfolio_metadata(session, borrower, 1, "PORTFOLIO_MANAGER", payload)
        assert result["borrower_id"] == borrower

    def test_allows_admin_role(self, session, borrower):
        """ADMIN role is allowed."""
        payload = PortfolioMetadataDTO(borrower_name="Admin Updated")
        result = update_portfolio_metadata(session, borrower, 1, "ADMIN", payload)
        assert result["borrower_id"] == borrower


class TestGeneralFieldUpdates:
    """Tests for non-financial field updates."""

    def test_updates_borrower_name(self, session, borrower):
        """Borrower name is persisted via borrower_repo.update."""
        payload = PortfolioMetadataDTO(borrower_name="New Name")
        result = update_portfolio_metadata(session, borrower, 1, "ADMIN", payload)
        assert result["financial_fields_changed"] is False

        # Verify persisted
        b = borrower_repo.get_by_id(session, borrower)
        assert b.borrower_name == "New Name"

    def test_updates_email(self, session, borrower):
        """Email is persisted."""
        payload = PortfolioMetadataDTO(email="new@example.com")
        update_portfolio_metadata(session, borrower, 1, "ADMIN", payload)
        b = borrower_repo.get_by_id(session, borrower)
        assert b.email == "new@example.com"

    def test_no_amortization_schedule_for_general_fields(self, session, borrower):
        """Non-financial updates do NOT include amortization_schedule in response."""
        payload = PortfolioMetadataDTO(borrower_name="Another Name")
        result = update_portfolio_metadata(session, borrower, 1, "ADMIN", payload)
        assert "amortization_schedule" not in result


class TestFinancialFieldUpdates:
    """Tests for financial field changes triggering schedule regeneration."""

    def test_interest_rate_change_triggers_regeneration(self, session, borrower):
        """Changing interest_rate sets financial_fields_changed=True and includes schedule."""
        payload = PortfolioMetadataDTO(interest_rate=Decimal("7.5"))
        result = update_portfolio_metadata(session, borrower, 1, "ADMIN", payload)
        assert result["financial_fields_changed"] is True
        assert "amortization_schedule" in result
        assert result["portfolio_interest_rate"] == 7.5

    def test_start_date_change_triggers_regeneration(self, session, borrower):
        """Changing start_date sets financial_fields_changed=True."""
        payload = PortfolioMetadataDTO(start_date=date(2024, 3, 1))
        result = update_portfolio_metadata(session, borrower, 1, "ADMIN", payload)
        assert result["financial_fields_changed"] is True
        assert "amortization_schedule" in result

    def test_end_date_change_triggers_regeneration(self, session, borrower):
        """Changing end_date sets financial_fields_changed=True."""
        payload = PortfolioMetadataDTO(end_date=date(2026, 1, 1))
        result = update_portfolio_metadata(session, borrower, 1, "ADMIN", payload)
        assert result["financial_fields_changed"] is True
        assert "amortization_schedule" in result

    def test_metadata_change_event_recorded(self, session, borrower):
        """Financial field change records a METADATA_CHANGE event."""
        payload = PortfolioMetadataDTO(interest_rate=Decimal("8.0"))
        update_portfolio_metadata(session, borrower, 1, "ADMIN", payload)

        events = portfolio_event_repo.list_events(session, borrower)
        metadata_events = [e for e in events if e["event_type"] == "METADATA_CHANGE"]
        assert len(metadata_events) >= 1
        assert metadata_events[-1]["created_by"] == 1


class TestResponseStructure:
    """Tests for the returned dict structure."""

    def test_response_contains_portfolio_state(self, session, borrower):
        """Response includes all portfolio state fields."""
        payload = PortfolioMetadataDTO(borrower_name="Test")
        result = update_portfolio_metadata(session, borrower, 1, "ADMIN", payload)
        assert "borrower_id" in result
        assert "portfolio_interest_rate" in result
        assert "portfolio_start_date" in result
        assert "portfolio_end_date" in result
        assert "portfolio_status" in result
        assert "outstanding_principal" in result
        assert "financial_fields_changed" in result
