# Feature: loan-portfolio-enhancements, Property 11: Accrual Ledger Serialization Round-Trip
"""
Property-based test for accrual ledger serialization round-trip.

Property 11: Accrual Ledger Serialization Round-Trip
Generate valid AccrualPeriod, serialize to DB format via insert_period,
deserialize back via get_ledger. Assert numeric fields match to 2dp
(daily_rate to 10dp) and dates are identical.

**Validates: Requirements 5.7, 5.9**
"""

import os

# Set DATABASE_URL to in-memory SQLite before any backend imports
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

import pytest
from hypothesis import given, settings, HealthCheck
from hypothesis.strategies import (
    composite,
    dates as st_dates,
    decimals,
    integers,
)
from sqlalchemy import text

from backend.data_access.db import engine, SessionLocal
from backend.data_access.init_db import init_db
from backend.data_access.accrual_ledger_repo import insert_period, get_ledger
from backend.business_logic.portfolio_calc_engine import AccrualPeriod


# ── Test Setup ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module", autouse=True)
def setup_database():
    """Initialize in-memory database schema once for this module."""
    init_db()
    yield


def _create_borrower(session) -> int:
    """Insert a minimal borrower row and return its ID."""
    session.execute(
        text("""
            INSERT INTO borrowers (borrower_name, created_at, updated_at)
            VALUES (:name, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """),
        {"name": "RoundTrip Test Borrower"},
    )
    row = session.execute(text("SELECT last_insert_rowid()")).fetchone()
    return row[0]


# ── Strategies ──────────────────────────────────────────────────────────────────

# Monetary values: positive decimals with 2 decimal places
monetary_strategy = decimals(
    min_value="0.01",
    max_value="9999999.99",
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# Daily rate: small positive decimals with up to 10 decimal places
daily_rate_strategy = decimals(
    min_value="0.0000000001",
    max_value="0.0100000000",
    places=10,
    allow_nan=False,
    allow_infinity=False,
)

# Days in period: 0 to 365
days_strategy = integers(min_value=0, max_value=365)

# Start dates: reasonable range
start_date_strategy = st_dates(
    min_value=date(2000, 1, 1),
    max_value=date(2099, 12, 31),
)


@composite
def accrual_period_strategy(draw):
    """
    Generate a valid AccrualPeriod with consistent values.
    closing_principal = opening_principal + capitalized_amount
    """
    opening_principal = draw(monetary_strategy)
    capitalized_amount = draw(monetary_strategy)
    closing_principal = (opening_principal + capitalized_amount).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    accrued_interest = draw(monetary_strategy)
    daily_rate = draw(daily_rate_strategy)
    days = draw(days_strategy)
    start = draw(start_date_strategy)
    # end_date is start + days (at least 0 days ahead)
    end = start + timedelta(days=max(days, 1))

    return AccrualPeriod(
        start_date=start,
        end_date=end,
        opening_principal=opening_principal,
        daily_rate=daily_rate,
        days=days,
        accrued_interest=accrued_interest,
        capitalized_amount=capitalized_amount,
        closing_principal=closing_principal,
    )


# ── Property Test ───────────────────────────────────────────────────────────────


class TestAccrualLedgerRoundTrip:
    """Property tests for accrual ledger serialization round-trip — Property 11."""

    @given(period=accrual_period_strategy())
    @settings(
        max_examples=50,
        suppress_health_check=[HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    def test_serialization_round_trip(self, period: AccrualPeriod):
        """
        Property 11: Accrual Ledger Serialization Round-Trip
        **Validates: Requirements 5.7, 5.9**

        Insert an AccrualPeriod via insert_period, retrieve via get_ledger.
        Assert:
        - Monetary fields (opening_principal, accrued_interest, capitalized_amount,
          closing_principal) match to 2dp
        - daily_rate matches to 10dp
        - dates are identical (period_start_date, period_end_date)
        - days_in_period matches exactly
        """
        session = SessionLocal()
        try:
            # Create a borrower for this test
            borrower_id = _create_borrower(session)
            session.commit()

            # Insert the accrual period
            insert_period(session, borrower_id, period)
            session.commit()

            # Retrieve the ledger
            rows = get_ledger(session, borrower_id)
            assert len(rows) == 1, (
                f"Expected 1 row, got {len(rows)}"
            )

            retrieved = rows[0]

            # Assert dates are identical
            expected_start = str(period.start_date)
            expected_end = str(period.end_date)
            actual_start = str(retrieved.period_start_date)
            actual_end = str(retrieved.period_end_date)

            assert actual_start == expected_start, (
                f"start_date mismatch: {actual_start} != {expected_start}"
            )
            assert actual_end == expected_end, (
                f"end_date mismatch: {actual_end} != {expected_end}"
            )

            # Assert days_in_period matches exactly
            assert retrieved.days_in_period == period.days, (
                f"days_in_period mismatch: {retrieved.days_in_period} != {period.days}"
            )

            # Assert monetary fields match to 2dp
            two_dp = Decimal("0.01")
            assert retrieved.opening_principal.quantize(two_dp, ROUND_HALF_UP) == period.opening_principal.quantize(two_dp, ROUND_HALF_UP), (
                f"opening_principal mismatch: {retrieved.opening_principal} != {period.opening_principal}"
            )
            assert retrieved.accrued_interest.quantize(two_dp, ROUND_HALF_UP) == period.accrued_interest.quantize(two_dp, ROUND_HALF_UP), (
                f"accrued_interest mismatch: {retrieved.accrued_interest} != {period.accrued_interest}"
            )
            assert retrieved.capitalized_amount.quantize(two_dp, ROUND_HALF_UP) == period.capitalized_amount.quantize(two_dp, ROUND_HALF_UP), (
                f"capitalized_amount mismatch: {retrieved.capitalized_amount} != {period.capitalized_amount}"
            )
            assert retrieved.closing_principal.quantize(two_dp, ROUND_HALF_UP) == period.closing_principal.quantize(two_dp, ROUND_HALF_UP), (
                f"closing_principal mismatch: {retrieved.closing_principal} != {period.closing_principal}"
            )

            # Assert daily_rate matches to 10dp
            ten_dp = Decimal("0.0000000001")
            assert retrieved.daily_rate.quantize(ten_dp, ROUND_HALF_UP) == period.daily_rate.quantize(ten_dp, ROUND_HALF_UP), (
                f"daily_rate mismatch: {retrieved.daily_rate} != {period.daily_rate}"
            )

        finally:
            session.close()
