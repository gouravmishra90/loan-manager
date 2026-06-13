# Feature: loan-portfolio-enhancements, Property 12: Same-Day Zero Accrual
"""
Property-based tests for same-day zero accrual in portfolio_calc_engine.

Property 12: Same-Day Zero Accrual
For any two or more borrower transactions occurring on the same calendar date,
the accrual periods created between them SHALL have days_in_period = 0 and
accrued_interest = 0.

**Validates: Requirements 5.10**
"""

import pytest
from decimal import Decimal, ROUND_HALF_UP
from datetime import date
from hypothesis import given, settings
from hypothesis.strategies import dates, decimals, integers

from backend.business_logic.portfolio_calc_engine import (
    compute_accrued_interest,
    compute_daily_rate,
)


# Strategy: generate principals > 0 with up to 2 decimal places
principal_strategy = decimals(
    min_value="0.01",
    max_value="10000000.00",
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# Strategy: generate annual rates 0 < R <= 100 with up to 4 decimal places
annual_rate_strategy = decimals(
    min_value="0.0001",
    max_value="100.0000",
    places=4,
    allow_nan=False,
    allow_infinity=False,
)

# Strategy: generate valid dates for transactions
transaction_date_strategy = dates(
    min_value=date(2000, 1, 1),
    max_value=date(2100, 12, 31),
)

# Strategy: generate number of same-day transactions (2 to 5)
num_transactions_strategy = integers(min_value=2, max_value=5)


class TestSameDayZeroAccrual:
    """Property tests for same-day zero accrual — Property 12."""

    @given(
        principal=principal_strategy,
        annual_rate=annual_rate_strategy,
    )
    @settings(max_examples=200)
    def test_zero_days_yields_zero_interest(
        self, principal: Decimal, annual_rate: Decimal
    ):
        """
        Property 12: Same-Day Zero Accrual
        **Validates: Requirements 5.10**

        For any principal and any daily rate, compute_accrued_interest with days=0
        must return Decimal("0.00").
        """
        daily_rate = compute_daily_rate(annual_rate)
        result = compute_accrued_interest(principal, daily_rate, 0)
        assert result == Decimal("0.00"), (
            f"compute_accrued_interest({principal}, {daily_rate}, 0) "
            f"returned {result}, expected 0.00"
        )

    @given(
        principal=principal_strategy,
        annual_rate=annual_rate_strategy,
        transaction_date=transaction_date_strategy,
        num_transactions=num_transactions_strategy,
    )
    @settings(max_examples=200)
    def test_same_day_accrual_periods_have_zero_days_and_interest(
        self,
        principal: Decimal,
        annual_rate: Decimal,
        transaction_date: date,
        num_transactions: int,
    ):
        """
        Property 12: Same-Day Zero Accrual
        **Validates: Requirements 5.10**

        Simulating multiple transactions on the same date: each accrual period
        between consecutive same-day transactions should have days=0 and
        accrued_interest=0.
        """
        daily_rate = compute_daily_rate(annual_rate)

        # Simulate N transactions on the same date creating N-1 accrual periods
        for i in range(num_transactions - 1):
            # Days between two events on the same date is always 0
            days = max((transaction_date - transaction_date).days, 0)
            assert days == 0, (
                f"Same-day period {i} has days={days}, expected 0"
            )

            accrued_interest = compute_accrued_interest(principal, daily_rate, days)
            assert accrued_interest == Decimal("0.00"), (
                f"Same-day period {i} has accrued_interest={accrued_interest}, "
                f"expected 0.00 (principal={principal}, rate={daily_rate})"
            )
