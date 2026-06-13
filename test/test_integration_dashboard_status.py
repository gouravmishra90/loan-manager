"""
Integration tests for dashboard portfolio status handling.

Validates:
- Requirement 6.3: Portfolios with status Paid_Off, Closed, or Matured continue
  to appear in dashboard listings with appropriate status labels.
- Requirement 6.4: Removed loans are excluded from portfolio detail view
  (only active loans shown).

Uses an in-memory SQLite database with full schema. Tests call the service/repo
layer directly to verify behavior independent of HTTP middleware.
"""

import os

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["RATE_LIMIT_PER_MIN"] = "10000"

import pytest
from datetime import date
from decimal import Decimal
from sqlalchemy import text

from backend.data_access.db import engine
from backend.data_access.init_db import init_db
from backend.data_access import borrower_repo
from backend.business_logic.portfolio_service import get_dashboard_portfolios


@pytest.fixture(scope="module", autouse=True)
def setup_database():
    """Initialize the in-memory database schema once for the module."""
    init_db()
    # Seed a test user for created_by references in portfolio_events
    with engine.connect() as conn:
        conn.execute(
            text("""
                INSERT OR IGNORE INTO users (user_id, username, email, password_hash, role, is_active)
                VALUES (1, 'testuser', 'test@example.com', 'hash', 'PORTFOLIO_MANAGER', TRUE)
            """)
        )
        conn.commit()
    yield


class TestDashboardPortfolioStatusListing:
    """
    Test that portfolios with all status values (Active, Paid_Off, Closed, Matured)
    appear in the dashboard listing with correct status labels.

    Validates: Requirement 6.3
    """

    def test_all_portfolio_statuses_appear_in_dashboard(self):
        """
        Create borrowers with different portfolio_status values and verify
        get_dashboard_portfolios returns all of them with correct status labels.
        """
        statuses = ["Active", "Paid_Off", "Closed", "Matured"]

        with engine.connect() as conn:
            # Insert borrowers with different statuses
            for i, status in enumerate(statuses, start=100):
                conn.execute(
                    text("""
                        INSERT INTO borrowers (
                            borrower_id, borrower_name, portfolio_status,
                            outstanding_principal, portfolio_interest_rate,
                            portfolio_start_date
                        )
                        VALUES (
                            :bid, :name, :status,
                            :principal, :rate, :start_date
                        )
                    """),
                    {
                        "bid": i,
                        "name": f"Borrower {status}",
                        "status": status,
                        "principal": 10000.00,
                        "rate": 6.5,
                        "start_date": "2025-01-01",
                    },
                )
            conn.commit()

        # Call get_dashboard_portfolios
        with engine.connect() as session:
            result = get_dashboard_portfolios(session)

        portfolios = result["portfolios"]

        # Verify all statuses are present
        status_map = {p["portfolio_status"]: p for p in portfolios}
        for status in statuses:
            assert status in status_map, (
                f"Portfolio with status '{status}' should appear in dashboard listing"
            )
            portfolio = status_map[status]
            assert portfolio["portfolio_status"] == status
            assert portfolio["borrower_name"] == f"Borrower {status}"

    def test_paid_off_portfolio_has_correct_status_label(self):
        """Verify Paid_Off portfolio specifically retains its status label."""
        with engine.connect() as session:
            result = get_dashboard_portfolios(session)

        paid_off = [
            p for p in result["portfolios"]
            if p["portfolio_status"] == "Paid_Off"
        ]
        assert len(paid_off) >= 1, "At least one Paid_Off portfolio should appear"
        assert paid_off[0]["portfolio_status"] == "Paid_Off"

    def test_closed_portfolio_has_correct_status_label(self):
        """Verify Closed portfolio specifically retains its status label."""
        with engine.connect() as session:
            result = get_dashboard_portfolios(session)

        closed = [
            p for p in result["portfolios"]
            if p["portfolio_status"] == "Closed"
        ]
        assert len(closed) >= 1, "At least one Closed portfolio should appear"
        assert closed[0]["portfolio_status"] == "Closed"

    def test_matured_portfolio_has_correct_status_label(self):
        """Verify Matured portfolio specifically retains its status label."""
        with engine.connect() as session:
            result = get_dashboard_portfolios(session)

        matured = [
            p for p in result["portfolios"]
            if p["portfolio_status"] == "Matured"
        ]
        assert len(matured) >= 1, "At least one Matured portfolio should appear"
        assert matured[0]["portfolio_status"] == "Matured"

    def test_total_current_value_includes_all_statuses(self):
        """Verify total_current_value aggregation includes all portfolio statuses."""
        with engine.connect() as session:
            result = get_dashboard_portfolios(session)

        # total_current_value should be a positive sum since we inserted portfolios
        # with outstanding_principal > 0
        assert result["total_current_value"] > Decimal("0.00")
        # Verify it equals the sum of all individual current_values
        individual_sum = sum(p["current_value"] for p in result["portfolios"])
        assert result["total_current_value"] == individual_sum.quantize(
            Decimal("0.01")
        )


class TestRemovedLoansExcludedFromDetail:
    """
    Test that removed (soft-deleted) loans are excluded from portfolio detail view.
    Only active (is_deleted=FALSE) loans should appear.

    Validates: Requirement 6.4
    """

    def test_deleted_loans_excluded_from_borrower_loans(self):
        """
        Create a borrower with one active loan and one deleted loan.
        Verify get_loans_for_borrower returns only the active loan.
        """
        borrower_id = 200

        with engine.connect() as conn:
            # Create the borrower
            conn.execute(
                text("""
                    INSERT INTO borrowers (
                        borrower_id, borrower_name, portfolio_status,
                        outstanding_principal, portfolio_interest_rate
                    )
                    VALUES (:bid, :name, 'Active', 5000.00, 6.5)
                """),
                {"bid": borrower_id, "name": "Detail Test Borrower"},
            )

            # Insert an active loan (is_deleted = FALSE)
            conn.execute(
                text("""
                    INSERT INTO loans (
                        loan_id, portfolio_manager_id, borrower_id, borrower_name,
                        principal, interest_rate, interest_rate_frequency,
                        loan_term_months, start_date, maturity_date,
                        current_balance, status, is_deleted
                    )
                    VALUES (
                        :lid, 1, :bid, 'Detail Test Borrower',
                        5000.00, 6.5, 'ANNUAL',
                        12, '2025-01-01', '2026-01-01',
                        5000.00, 'Active', FALSE
                    )
                """),
                {"lid": 501, "bid": borrower_id},
            )

            # Insert a deleted loan (is_deleted = TRUE)
            conn.execute(
                text("""
                    INSERT INTO loans (
                        loan_id, portfolio_manager_id, borrower_id, borrower_name,
                        principal, interest_rate, interest_rate_frequency,
                        loan_term_months, start_date, maturity_date,
                        current_balance, status, is_deleted
                    )
                    VALUES (
                        :lid, 1, :bid, 'Detail Test Borrower',
                        3000.00, 7.0, 'ANNUAL',
                        12, '2025-02-01', '2026-02-01',
                        3000.00, 'Active', TRUE
                    )
                """),
                {"lid": 502, "bid": borrower_id},
            )
            conn.commit()

        # Call get_loans_for_borrower
        with engine.connect() as session:
            loans = borrower_repo.get_loans_for_borrower(session, borrower_id)

        # Should only return the active loan (loan_id=501)
        assert len(loans) == 1, (
            f"Expected 1 active loan, got {len(loans)}. "
            "Deleted loans should be excluded."
        )
        assert loans[0].loan_id == 501
        assert loans[0].is_deleted == False

    def test_multiple_active_loans_all_returned(self):
        """
        Create a borrower with multiple active loans and no deleted loans.
        Verify all active loans are returned.
        """
        borrower_id = 201

        with engine.connect() as conn:
            # Create the borrower
            conn.execute(
                text("""
                    INSERT INTO borrowers (
                        borrower_id, borrower_name, portfolio_status,
                        outstanding_principal, portfolio_interest_rate
                    )
                    VALUES (:bid, :name, 'Active', 15000.00, 6.5)
                """),
                {"bid": borrower_id, "name": "Multi Loan Borrower"},
            )

            # Insert 3 active loans
            for lid, principal in [(601, 5000), (602, 4000), (603, 6000)]:
                conn.execute(
                    text("""
                        INSERT INTO loans (
                            loan_id, portfolio_manager_id, borrower_id, borrower_name,
                            principal, interest_rate, interest_rate_frequency,
                            loan_term_months, start_date, maturity_date,
                            current_balance, status, is_deleted
                        )
                        VALUES (
                            :lid, 1, :bid, 'Multi Loan Borrower',
                            :principal, 6.5, 'ANNUAL',
                            12, '2025-01-01', '2026-01-01',
                            :principal, 'Active', FALSE
                        )
                    """),
                    {"lid": lid, "bid": borrower_id, "principal": principal},
                )
            conn.commit()

        # Call get_loans_for_borrower
        with engine.connect() as session:
            loans = borrower_repo.get_loans_for_borrower(session, borrower_id)

        assert len(loans) == 3, (
            f"Expected 3 active loans, got {len(loans)}"
        )
        loan_ids = {loan.loan_id for loan in loans}
        assert loan_ids == {601, 602, 603}

    def test_all_deleted_loans_returns_empty(self):
        """
        Create a borrower with only deleted loans.
        Verify get_loans_for_borrower returns an empty list.
        """
        borrower_id = 202

        with engine.connect() as conn:
            # Create the borrower
            conn.execute(
                text("""
                    INSERT INTO borrowers (
                        borrower_id, borrower_name, portfolio_status,
                        outstanding_principal, portfolio_interest_rate
                    )
                    VALUES (:bid, :name, 'Active', 0.00, 6.5)
                """),
                {"bid": borrower_id, "name": "All Deleted Borrower"},
            )

            # Insert 2 deleted loans
            for lid in [701, 702]:
                conn.execute(
                    text("""
                        INSERT INTO loans (
                            loan_id, portfolio_manager_id, borrower_id, borrower_name,
                            principal, interest_rate, interest_rate_frequency,
                            loan_term_months, start_date, maturity_date,
                            current_balance, status, is_deleted
                        )
                        VALUES (
                            :lid, 1, :bid, 'All Deleted Borrower',
                            2000.00, 6.5, 'ANNUAL',
                            12, '2025-01-01', '2026-01-01',
                            2000.00, 'Active', TRUE
                        )
                    """),
                    {"lid": lid, "bid": borrower_id},
                )
            conn.commit()

        # Call get_loans_for_borrower
        with engine.connect() as session:
            loans = borrower_repo.get_loans_for_borrower(session, borrower_id)

        assert len(loans) == 0, (
            f"Expected 0 loans (all deleted), got {len(loans)}"
        )
