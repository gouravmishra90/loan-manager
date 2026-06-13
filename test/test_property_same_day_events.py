# Feature: portfolio-centric-lending, Property 5: Same-day events produce zero-interest accrual periods
"""
Property-based tests for same-day event processing in portfolio_service.

**Validates: Requirements 2.6, 9.1, 9.2, 9.3**

Property 5: Same-day events produce zero-interest accrual periods
For any sequence of N portfolio events sharing the same calendar date,
the system SHALL create N accrual periods. All periods after the first
SHALL have days = 0 and accrued_interest = 0.00. Events SHALL be ordered
by ascending creation timestamp.
"""

import os

# Set DATABASE_URL to in-memory SQLite before any backend imports
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["RATE_LIMIT_PER_MIN"] = "10000"

import pytest
from datetime import date
from decimal import Decimal
from hypothesis import given, settings, assume
from hypothesis.strategies import integers, decimals, lists, composite

from sqlalchemy import text

from backend.data_access.db import engine, SessionLocal
from backend.data_access.init_db import init_db
from backend.data_access import accrual_ledger_repo, borrower_repo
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

# N: number of same-day events (2-5)
num_events_strategy = integers(min_value=2, max_value=5)

# Disbursement amounts: positive values between 100 and 100,000
amount_strategy = decimals(
    min_value=Decimal("100.00"),
    max_value=Decimal("100000.00"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)


@composite
def same_day_events_strategy(draw):
    """Generate N disbursement amounts for same-day events."""
    n = draw(num_events_strategy)
    amounts = [draw(amount_strategy) for _ in range(n)]
    return amounts


# ── Property Test ──────────────────────────────────────────────────────────────

class TestSameDayEventsZeroInterest:
    """Property 5: Same-day events produce zero-interest accrual periods."""

    @given(amounts=same_day_events_strategy())
    @settings(max_examples=50)
    def test_same_day_events_produce_zero_interest_periods(self, amounts):
        """
        Property 5: For N events on same date, verify N accrual periods created;
        periods after first have days=0 and accrued_interest=0.00;
        ordered by creation timestamp.

        **Validates: Requirements 2.6, 9.1, 9.2, 9.3**
        """
        n = len(amounts)
        event_date = date(2024, 6, 15)
        user_id = 1

        session = SessionLocal()
        try:
            # Create a fresh borrower for this test iteration
            borrower_id = _create_borrower(session, f"Borrower-SameDay")
            session.commit()

            # Record N DISBURSEMENT events all on the same date
            for amount in amounts:
                event = PortfolioEventDTO(
                    event_type="DISBURSEMENT",
                    event_date=event_date,
                    amount=amount,
                )
                record_portfolio_event(session, borrower_id, user_id, event)
                session.commit()

            # Query accrual ledger for this borrower
            ledger = accrual_ledger_repo.get_ledger(session, borrower_id)

            # ── Verify: N accrual periods created ─────────────────────────
            assert len(ledger) == n, (
                f"Expected {n} accrual periods but got {len(ledger)}"
            )

            # ── Verify: periods after first have days=0 and accrued_interest=0.00
            for i in range(1, n):
                period = ledger[i]
                assert period.days_in_period == 0, (
                    f"Period {i} expected days=0 but got {period.days_in_period}"
                )
                assert period.accrued_interest == Decimal("0.00"), (
                    f"Period {i} expected accrued_interest=0.00 "
                    f"but got {period.accrued_interest}"
                )

            # ── Verify: ordered by created_at (ascending) ─────────────────
            created_timestamps = [p.created_at for p in ledger]
            for i in range(1, len(created_timestamps)):
                assert created_timestamps[i] >= created_timestamps[i - 1], (
                    f"Periods not ordered by created_at: "
                    f"{created_timestamps[i - 1]} > {created_timestamps[i]}"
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
