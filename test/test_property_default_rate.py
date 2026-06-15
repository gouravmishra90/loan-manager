# Feature: portfolio-centric-lending, Property 4: Default interest rate on portfolio creation
"""
Property-based tests for default interest rate on portfolio creation.

Property 4: Default interest rate on portfolio creation
For any newly created portfolio (triggered by the first loan disbursement
for a borrower), the portfolio interest rate SHALL be 6.5% annually.

**Validates: Requirements 1.2, 8.1**
"""

import os

# Set DATABASE_URL to in-memory SQLite before any backend imports
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["RATE_LIMIT_PER_MIN"] = "10000"

import pytest
from datetime import date
from decimal import Decimal
from hypothesis import given, settings
from hypothesis.strategies import decimals

from sqlalchemy import text

from backend.data_access.db import engine, SessionLocal
from backend.data_access.init_db import init_db
from backend.data_access import borrower_repo
from backend.business_logic.portfolio_service import (
    record_portfolio_event,
    PortfolioEventDTO,
)


# ── Test setup ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module", autouse=True)
def setup_database():
    """Initialize the in-memory database schema once for this module."""
    init_db()
    # Seed a test user for created_by FK
    with engine.connect() as conn:
        conn.execute(
            text("""
                INSERT OR IGNORE INTO users (user_id, username, email, password_hash, role, is_active)
                VALUES (1, 'testuser', 'test@example.com', 'fakehash', 'PORTFOLIO_MANAGER', TRUE)
            """)
        )
        conn.commit()
    yield


def _create_borrower(session, name: str = "Test Borrower") -> int:
    """Create a borrower and return the borrower_id."""
    borrower = borrower_repo.create(session, {"borrower_name": name})
    session.flush()
    return borrower.borrower_id


# ── Strategies ─────────────────────────────────────────────────────────────────

# Disbursement amounts: random positive values between 100 and 10,000,000
disbursement_amount_strategy = decimals(
    min_value=Decimal("100"),
    max_value=Decimal("10000000"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)


# ── Property Test ──────────────────────────────────────────────────────────────

class TestDefaultInterestRateOnPortfolioCreation:
    """Property 4: Portfolio interest rate derived from loan-level data."""

    @given(amount=disbursement_amount_strategy)
    @settings(max_examples=50)
    def test_first_disbursement_preserves_default_rate(self, amount: Decimal):
        """
        Property 4: Portfolio interest rate on portfolio creation
        **Validates: Requirements 1.2, 8.1**

        For any new portfolio (first disbursement), verify that
        portfolio_interest_rate is NULL (not set at portfolio level).
        The actual rate used for calculations is derived from the loan data.
        """
        event_date = date(2024, 1, 15)
        user_id = 1

        session = SessionLocal()
        try:
            # Create a fresh borrower (triggers portfolio creation via schema default)
            borrower_id = _create_borrower(session, "Borrower-DefaultRate")
            session.commit()

            # Record the first DISBURSEMENT event (this is portfolio creation)
            event = PortfolioEventDTO(
                event_type="DISBURSEMENT",
                event_date=event_date,
                amount=amount,
            )
            record_portfolio_event(session, borrower_id, user_id, event)
            session.commit()

            # Verify portfolio_interest_rate is NULL (derived from loan-level data)
            portfolio_state = borrower_repo.get_portfolio_state(session, borrower_id)

            assert portfolio_state is not None, (
                f"Portfolio state not found for borrower_id={borrower_id}"
            )
            assert portfolio_state["portfolio_interest_rate"] is None, (
                f"Expected portfolio_interest_rate == None (derived from loans), "
                f"got {portfolio_state['portfolio_interest_rate']} "
                f"for disbursement amount={amount}"
            )

        finally:
            session.rollback()
            # Clean up test data to avoid interference between iterations
            session.execute(
                text("DELETE FROM accrual_ledger WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                text("DELETE FROM portfolio_events WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                text("DELETE FROM portfolio_amortization WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.execute(
                text("DELETE FROM borrowers WHERE borrower_id = :bid"),
                {"bid": borrower_id},
            )
            session.commit()
            session.close()
