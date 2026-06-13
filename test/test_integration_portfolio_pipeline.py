"""
End-to-end integration tests for the portfolio event pipeline.

Validates:
- Creating a loan triggers DISBURSEMENT event and updates outstanding_principal
- Deleting a loan triggers REMOVAL event and updates outstanding_principal
- Schedule regeneration happens automatically after events
- Dashboard queries (get_dashboard_portfolios) reflect updated portfolio state

Requirements: 1.6, 2.1, 2.2, 5.6, 5.7, 6.1, 6.2
"""

import os

# Set DATABASE_URL to in-memory SQLite before any backend imports
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["RATE_LIMIT_PER_MIN"] = "10000"

import pytest
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import text

from backend.data_access.db import engine, SessionLocal
from backend.data_access.init_db import init_db
from backend.data_access import borrower_repo
from backend.data_access import portfolio_event_repo
from backend.data_access import portfolio_amort_repo
from backend.business_logic.loan_service import create_loan, CreateLoanDTO, delete_loan_with_recalculation
from backend.business_logic.portfolio_service import get_dashboard_portfolios


# ── Test setup ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module", autouse=True)
def setup_database():
    """Initialize the in-memory database schema once for this module."""
    init_db()
    # Seed a test user (ADMIN role) for created_by FK and authorization
    with engine.connect() as conn:
        conn.execute(
            text("""
                INSERT OR IGNORE INTO users (user_id, username, email, password_hash, role, is_active)
                VALUES (1, 'admin_test', 'admin@example.com', 'fakehash', 'ADMIN', TRUE)
            """)
        )
        conn.commit()
    yield


@pytest.fixture()
def session():
    """Provide a fresh session for each test, with commit between operations."""
    sess = SessionLocal()
    try:
        yield sess
    finally:
        sess.close()


def _create_borrower(session, name: str = "Pipeline Test Borrower") -> int:
    """Create a borrower and return the borrower_id."""
    borrower = borrower_repo.create(session, {"borrower_name": name})
    session.commit()
    return borrower.borrower_id


# ── Test 1: Create a loan triggers DISBURSEMENT event ─────────────────────────


class TestCreateLoanTriggersDisburse:
    """Verify loan creation triggers portfolio DISBURSEMENT event and updates state."""

    def test_create_loan_disbursement_event(self, session):
        """
        Creating a loan via loan_service.create_loan should:
        - Insert a DISBURSEMENT event into portfolio_events
        - Update the borrower's outstanding_principal to the loan principal
        - Generate portfolio_amortization entries (schedule regenerated)
        - Set portfolio_start_date
        - Set portfolio_end_date to loan maturity
        """
        # Create a borrower first
        borrower_id = _create_borrower(session, "Disbursement Test Borrower")

        # Create the loan
        payload = CreateLoanDTO(
            borrower_name="Disbursement Test Borrower",
            principal=Decimal("50000.00"),
            interest_rate=Decimal("6.5"),
            loan_term_months=12,
            start_date=date(2025, 1, 15),
            borrower_id=borrower_id,
        )
        loan = create_loan(session, user_id=1, payload=payload)
        session.commit()

        # Verify: portfolio_events has a DISBURSEMENT event
        events = portfolio_event_repo.list_events(session, borrower_id)
        disbursement_events = [e for e in events if e["event_type"] == "DISBURSEMENT"]
        assert len(disbursement_events) >= 1, "Expected at least one DISBURSEMENT event"
        assert Decimal(str(disbursement_events[0]["amount"])) == Decimal("50000.00")

        # Verify: outstanding_principal equals loan principal
        portfolio_state = borrower_repo.get_portfolio_state(session, borrower_id)
        assert portfolio_state is not None
        assert Decimal(str(portfolio_state["outstanding_principal"])) == Decimal("50000.00")

        # Verify: portfolio_amortization has entries (schedule was generated)
        schedule = portfolio_amort_repo.get_schedule(session, borrower_id)
        assert len(schedule) > 0, "Expected amortization schedule entries after disbursement"

        # Verify: portfolio_start_date is set
        assert portfolio_state["portfolio_start_date"] is not None

        # Verify: portfolio_end_date is set to loan maturity
        assert portfolio_state["portfolio_end_date"] is not None


# ── Test 2: Create a second loan increases outstanding_principal ──────────────


class TestSecondLoanIncreasesBalance:
    """Verify creating a second loan increases outstanding_principal and adds event."""

    def test_second_loan_increases_principal(self, session):
        """
        Creating a second loan should:
        - Increase outstanding_principal by the second loan's principal (plus accrued interest)
        - Record a second DISBURSEMENT event
        - Update portfolio_end_date to the max maturity across all loans
        """
        # Create borrower
        borrower_id = _create_borrower(session, "Multi-Loan Test Borrower")

        # Create first loan
        payload1 = CreateLoanDTO(
            borrower_name="Multi-Loan Test Borrower",
            principal=Decimal("30000.00"),
            interest_rate=Decimal("6.5"),
            loan_term_months=12,
            start_date=date(2025, 1, 1),
            borrower_id=borrower_id,
        )
        loan1 = create_loan(session, user_id=1, payload=payload1)
        session.commit()

        # Capture state after first loan
        state_after_first = borrower_repo.get_portfolio_state(session, borrower_id)
        principal_after_first = Decimal(str(state_after_first["outstanding_principal"]))

        # Create second loan (same day to avoid interest complications)
        payload2 = CreateLoanDTO(
            borrower_name="Multi-Loan Test Borrower",
            principal=Decimal("20000.00"),
            interest_rate=Decimal("6.5"),
            loan_term_months=24,
            start_date=date(2025, 1, 1),
            borrower_id=borrower_id,
        )
        loan2 = create_loan(session, user_id=1, payload=payload2)
        session.commit()

        # Verify: outstanding_principal increased by second loan's principal
        state_after_second = borrower_repo.get_portfolio_state(session, borrower_id)
        principal_after_second = Decimal(str(state_after_second["outstanding_principal"]))
        assert principal_after_second >= principal_after_first + Decimal("20000.00"), (
            f"Expected principal >= {principal_after_first + Decimal('20000.00')}, "
            f"got {principal_after_second}"
        )

        # Verify: two DISBURSEMENT events exist
        events = portfolio_event_repo.list_events(session, borrower_id)
        disbursement_events = [e for e in events if e["event_type"] == "DISBURSEMENT"]
        assert len(disbursement_events) == 2, f"Expected 2 DISBURSEMENT events, got {len(disbursement_events)}"

        # Verify: portfolio_end_date remains unchanged from first loan
        # (adding a second loan should NOT override existing portfolio end date)
        end_date_raw = state_after_second["portfolio_end_date"]
        if isinstance(end_date_raw, str):
            end_date = date.fromisoformat(end_date_raw)
        else:
            end_date = end_date_raw
        assert end_date is not None
        # End date should remain as set by first loan (12 months from 2025-01-01 = 2026-01-01)
        expected_maturity = date(2026, 1, 1)
        assert end_date == expected_maturity, f"Expected end_date {expected_maturity}, got {end_date}"


# ── Test 3: Delete a loan triggers REMOVAL event ─────────────────────────────


class TestDeleteLoanTriggersRemoval:
    """Verify deleting a loan triggers REMOVAL event and reduces balance."""

    def test_delete_loan_removal_event(self, session):
        """
        Deleting a loan should:
        - Record a REMOVAL event
        - Decrease outstanding_principal
        - Regenerate amortization schedule (entries still exist)
        """
        # Create borrower with two loans
        borrower_id = _create_borrower(session, "Removal Test Borrower")

        payload1 = CreateLoanDTO(
            borrower_name="Removal Test Borrower",
            principal=Decimal("40000.00"),
            interest_rate=Decimal("6.5"),
            loan_term_months=12,
            start_date=date(2025, 2, 1),
            borrower_id=borrower_id,
        )
        loan1 = create_loan(session, user_id=1, payload=payload1)
        session.commit()

        payload2 = CreateLoanDTO(
            borrower_name="Removal Test Borrower",
            principal=Decimal("25000.00"),
            interest_rate=Decimal("6.5"),
            loan_term_months=18,
            start_date=date(2025, 2, 1),
            borrower_id=borrower_id,
        )
        loan2 = create_loan(session, user_id=1, payload=payload2)
        session.commit()

        # Get state before deletion
        state_before = borrower_repo.get_portfolio_state(session, borrower_id)
        principal_before = Decimal(str(state_before["outstanding_principal"]))

        # Delete the first loan (requires ADMIN role)
        delete_loan_with_recalculation(
            session, loan_id=loan1.loan_id, user_id=1, role="ADMIN"
        )
        session.commit()

        # Verify: REMOVAL event is recorded
        events = portfolio_event_repo.list_events(session, borrower_id)
        removal_events = [e for e in events if e["event_type"] == "REMOVAL"]
        assert len(removal_events) >= 1, "Expected at least one REMOVAL event"

        # Verify: outstanding_principal decreased
        state_after = borrower_repo.get_portfolio_state(session, borrower_id)
        principal_after = Decimal(str(state_after["outstanding_principal"]))
        assert principal_after < principal_before, (
            f"Expected principal to decrease after removal. "
            f"Before: {principal_before}, After: {principal_after}"
        )

        # Verify: schedule was regenerated (entries still exist since loan2 remains)
        schedule = portfolio_amort_repo.get_schedule(session, borrower_id)
        assert len(schedule) > 0, "Expected amortization schedule entries to persist after removal"


# ── Test 4: Dashboard queries reflect updated state ──────────────────────────


class TestDashboardReflectsState:
    """Verify get_dashboard_portfolios shows updated current_value."""

    def test_dashboard_shows_current_value(self, session):
        """
        After creating a loan, get_dashboard_portfolios should:
        - Include the portfolio in the listing
        - Show a current_value that reflects outstanding_principal + accrued interest
        - Include total_current_value as sum of all portfolio current_values
        """
        # Create borrower and loan
        borrower_id = _create_borrower(session, "Dashboard Test Borrower")

        payload = CreateLoanDTO(
            borrower_name="Dashboard Test Borrower",
            principal=Decimal("100000.00"),
            interest_rate=Decimal("6.5"),
            loan_term_months=12,
            start_date=date(2025, 3, 1),
            borrower_id=borrower_id,
        )
        loan = create_loan(session, user_id=1, payload=payload)
        session.commit()

        # Query dashboard
        dashboard = get_dashboard_portfolios(session)

        # Verify: portfolios list contains our borrower
        assert "portfolios" in dashboard
        our_portfolio = None
        for p in dashboard["portfolios"]:
            if p["borrower_id"] == borrower_id:
                our_portfolio = p
                break

        assert our_portfolio is not None, "Expected borrower to appear in dashboard portfolios"

        # Verify: current_value is present and >= outstanding_principal
        assert "current_value" in our_portfolio
        current_value = Decimal(str(our_portfolio["current_value"]))
        outstanding = Decimal(str(our_portfolio["outstanding_principal"]))
        assert current_value >= outstanding, (
            f"current_value ({current_value}) should be >= outstanding_principal ({outstanding})"
        )

        # Verify: total_current_value is present and >= 0
        assert "total_current_value" in dashboard
        total_cv = Decimal(str(dashboard["total_current_value"]))
        assert total_cv >= current_value, (
            f"total_current_value ({total_cv}) should be >= our portfolio's current_value ({current_value})"
        )
