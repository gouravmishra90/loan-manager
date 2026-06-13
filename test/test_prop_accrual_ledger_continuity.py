# Feature: loan-portfolio-enhancements, Property 10: Accrual Ledger Continuity
"""
Property-based tests for accrual ledger continuity.

**Validates: Requirements 5.5, 5.6**

Property 10: Accrual Ledger Continuity
For any sequence of N consecutive accrual periods for a borrower (N >= 2),
period[i].closing_principal SHALL equal period[i+1].opening_principal,
and period[i].period_end_date SHALL equal period[i+1].period_start_date,
ensuring no gaps or overlaps in time or balance.
"""

import os

# Set DATABASE_URL to in-memory SQLite before any backend imports
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import pytest
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from hypothesis import given, settings
from hypothesis.strategies import (
    composite,
    decimals,
    integers,
    lists,
    dates as st_dates,
)

from backend.data_access.db import engine, SessionLocal
from backend.data_access.init_db import init_db
from backend.data_access.accrual_ledger_repo import insert_period, get_ledger
from backend.business_logic.portfolio_calc_engine import (
    AccrualPeriod,
    compute_daily_rate,
    compute_accrued_interest,
)
from sqlalchemy import text


# ── Test Setup ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module", autouse=True)
def setup_database():
    """Initialize the in-memory database schema once for the module."""
    init_db()
    yield


def _insert_borrower(session, name: str = "Test Borrower") -> int:
    """Insert a test borrower and return the borrower_id."""
    result = session.execute(
        text(
            "INSERT INTO borrowers (borrower_name, email) VALUES (:name, :email)"
        ),
        {"name": name, "email": "test@example.com"},
    )
    session.flush()
    return result.lastrowid


# ── Strategies ─────────────────────────────────────────────────────────────────

# Opening principal: realistic loan amounts from 100 to 10 million
opening_principal_strategy = decimals(
    min_value="100.00",
    max_value="10000000.00",
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# Annual rate: 0.01% to 50% with up to 4 decimal places
annual_rate_strategy = decimals(
    min_value="0.0100",
    max_value="50.0000",
    places=4,
    allow_nan=False,
    allow_infinity=False,
)

# Number of periods: 2 to 5
num_periods_strategy = integers(min_value=2, max_value=5)

# Days per period: 1 to 90
days_per_period_strategy = integers(min_value=1, max_value=90)

# Start date within a reasonable range
start_date_strategy = st_dates(
    min_value=date(2020, 1, 1),
    max_value=date(2024, 12, 1),
)


@composite
def accrual_period_sequence(draw):
    """
    Generate a valid sequence of N chained AccrualPeriod objects.

    Each period chains correctly:
    - period[i].closing_principal == period[i+1].opening_principal
    - period[i].end_date == period[i+1].start_date
    """
    n = draw(num_periods_strategy)
    initial_principal = draw(opening_principal_strategy)
    annual_rate = draw(annual_rate_strategy)
    start = draw(start_date_strategy)

    daily_rate = compute_daily_rate(annual_rate)

    periods = []
    current_principal = initial_principal
    current_date = start

    for _ in range(n):
        days_in_period = draw(days_per_period_strategy)
        period_end = current_date + timedelta(days=days_in_period)

        accrued = compute_accrued_interest(current_principal, daily_rate, days_in_period)
        # Capitalized amount equals accrued interest (standard capitalization)
        capitalized = accrued
        closing = current_principal + capitalized

        period = AccrualPeriod(
            start_date=current_date,
            end_date=period_end,
            opening_principal=current_principal,
            daily_rate=daily_rate,
            days=days_in_period,
            accrued_interest=accrued,
            capitalized_amount=capitalized,
            closing_principal=closing,
        )
        periods.append(period)

        # Chain for next period
        current_principal = closing
        current_date = period_end

    return periods


# ── Property Tests ─────────────────────────────────────────────────────────────

class TestAccrualLedgerContinuity:
    """Property-based tests for accrual ledger continuity through DB round-trip."""

    @given(periods=accrual_period_sequence())
    @settings(max_examples=50, deadline=None)
    def test_closing_principal_equals_next_opening_principal(self, periods):
        """
        Property 10: For any sequence of N >= 2 consecutive accrual periods,
        period[i].closing_principal == period[i+1].opening_principal after
        persistence and retrieval.

        **Validates: Requirements 5.5, 5.6**
        """
        session = SessionLocal()
        try:
            # Insert a fresh borrower for this test run
            borrower_id = _insert_borrower(session)

            # Insert all periods into the accrual ledger
            for period in periods:
                insert_period(session, borrower_id, period)
            session.commit()

            # Retrieve ledger entries
            ledger = get_ledger(session, borrower_id)

            # Verify we got all periods back
            assert len(ledger) == len(periods), (
                f"Expected {len(periods)} periods, got {len(ledger)}"
            )

            # Assert continuity: closing_principal[i] == opening_principal[i+1]
            for i in range(len(ledger) - 1):
                assert ledger[i].closing_principal == ledger[i + 1].opening_principal, (
                    f"Continuity violation at period {i}: "
                    f"closing_principal={ledger[i].closing_principal} != "
                    f"opening_principal={ledger[i + 1].opening_principal}"
                )
        finally:
            session.rollback()
            session.close()

    @given(periods=accrual_period_sequence())
    @settings(max_examples=50, deadline=None)
    def test_period_end_date_equals_next_start_date(self, periods):
        """
        Property 10: For any sequence of N >= 2 consecutive accrual periods,
        period[i].period_end_date == period[i+1].period_start_date after
        persistence and retrieval.

        **Validates: Requirements 5.5, 5.6**
        """
        session = SessionLocal()
        try:
            # Insert a fresh borrower for this test run
            borrower_id = _insert_borrower(session)

            # Insert all periods into the accrual ledger
            for period in periods:
                insert_period(session, borrower_id, period)
            session.commit()

            # Retrieve ledger entries
            ledger = get_ledger(session, borrower_id)

            # Verify we got all periods back
            assert len(ledger) == len(periods), (
                f"Expected {len(periods)} periods, got {len(ledger)}"
            )

            # Assert date continuity: period_end_date[i] == period_start_date[i+1]
            for i in range(len(ledger) - 1):
                end_date = ledger[i].period_end_date
                start_date = ledger[i + 1].period_start_date

                # Handle string dates from SQLite
                if isinstance(end_date, str):
                    end_date = date.fromisoformat(end_date)
                if isinstance(start_date, str):
                    start_date = date.fromisoformat(start_date)

                assert end_date == start_date, (
                    f"Date continuity violation at period {i}: "
                    f"period_end_date={end_date} != "
                    f"period_start_date={start_date}"
                )
        finally:
            session.rollback()
            session.close()
