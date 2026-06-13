# Feature: portfolio-centric-lending, Property 8: Future month projection uses daily compounding
"""
Property-based tests for future month projection in generate_monthly_projection.

Property 8: Future month projection uses daily compounding
For any future month in the projection report with opening balance B > 0 and D days
in the month, the closing balance SHALL equal B + B × daily_rate × D, rounded to 2
decimal places (when no events occur in that month).

Note: The current implementation uses simple daily pro-rata interest (P × rate × days)
rather than exponential compounding ((1 + rate)^days). This test validates the actual
implementation behavior.

**Validates: Requirements 7.5**
"""

import pytest
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from hypothesis import given, settings, assume
from hypothesis.strategies import integers, decimals
import calendar

from backend.business_logic.portfolio_calc_engine import (
    generate_monthly_projection,
    LoanSummary,
    compute_daily_rate,
    compute_accrued_interest,
)


# Strategies
balance_strategy = decimals(
    min_value=Decimal("1000"),
    max_value=Decimal("1000000"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

rate_strategy = decimals(
    min_value=Decimal("1.00"),
    max_value=Decimal("20.00"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

_MONETARY_PRECISION = Decimal("0.01")


class TestFutureMonthCompounding:
    """Property tests for future month projection — Property 8."""

    @given(balance=balance_strategy, rate=rate_strategy)
    @settings(max_examples=50)
    def test_future_month_closing_balance_uses_daily_prorata(
        self, balance: Decimal, rate: Decimal
    ):
        """
        Property 8: Future month projection uses daily compounding
        **Validates: Requirements 7.5**

        For a fully future month with opening balance B > 0 and D days,
        closing balance = B + B × daily_rate × D (rounded to 2dp),
        when no portfolio events occur in that month.

        Setup: We create a loan starting 2024-01-01 with the given balance,
        set current_date to 2024-01-15 (mid first month), and check a fully
        future month (2024-02-01 to 2024-02-29). The second month is fully
        future since month_start (2024-02-01) > current_date (2024-01-15).
        The first month's closing balance becomes the second month's opening.
        """
        # Use a fixed timeline for deterministic testing:
        # Loan starts 2024-01-01, maturity 2024-06-30
        # current_date = 2024-01-15 (makes all months from Feb onward "future")
        loan_start = date(2024, 1, 1)
        maturity_date = date(2024, 6, 30)
        current_date = date(2024, 1, 15)

        # Create a loan summary with the generated balance and rate
        loan = LoanSummary(
            loan_id=1,
            principal=balance,
            start_date=loan_start,
            maturity_date=maturity_date,
            interest_rate=rate,
            created_at=loan_start,
        )

        # Create portfolio events for the disbursement
        portfolio_events = [
            {
                "event_type": "DISBURSEMENT",
                "event_date": loan_start,
                "amount": balance,
            }
        ]

        # Generate the monthly projection with no accrual ledger
        # (all months will use projection logic since no actual ledger data)
        rows = generate_monthly_projection(
            borrower_id=1,
            accrual_ledger=[],
            loans=[loan],
            common_maturity_date=maturity_date,
            current_date=current_date,
            effective_annual_rate=rate,
            portfolio_events=portfolio_events,
        )

        # Find the first fully-future month (month_start > current_date)
        # The first month is Jan 2024 (contains current_date, so it's "current")
        # The second month is Feb 2024 (fully future)
        assert len(rows) >= 2, f"Expected at least 2 months, got {len(rows)}"

        # The second row (index 1) is Feb 2024 - fully future
        future_row = rows[1]
        assert future_row.month_year == "2024-02"

        # Get the opening balance of this future month (= closing of previous month)
        B = future_row.opening_balance

        # Compute expected interest and closing balance
        daily_rate = compute_daily_rate(rate)

        # Days in Feb 2024: month_end - month_start + 1
        # Feb 2024 has 29 days (2024 is a leap year)
        # days_in_month = (month_end - month_start).days + 1
        feb_start = date(2024, 2, 1)
        feb_end = date(2024, 2, 29)  # leap year
        days_in_month = (feb_end - feb_start).days + 1  # 29

        # Expected: interest = B × daily_rate × days_in_month
        expected_interest = compute_accrued_interest(B, daily_rate, days_in_month)

        # Expected closing = opening + interest
        expected_closing = (B + expected_interest).quantize(
            _MONETARY_PRECISION, rounding=ROUND_HALF_UP
        )

        assert future_row.closing_balance == expected_closing, (
            f"Future month closing mismatch: "
            f"opening={B}, rate={rate}%, days={days_in_month}, "
            f"daily_rate={daily_rate}, "
            f"expected_interest={expected_interest}, "
            f"expected_closing={expected_closing}, "
            f"actual_closing={future_row.closing_balance}"
        )

        # Also verify interest_capitalized matches
        assert future_row.interest_capitalized == expected_interest, (
            f"Future month interest_capitalized mismatch: "
            f"expected={expected_interest}, actual={future_row.interest_capitalized}"
        )
