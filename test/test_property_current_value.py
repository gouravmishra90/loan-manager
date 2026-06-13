# Feature: portfolio-centric-lending, Property 13: Current Value computation correctness
"""
Property-based tests for compute_current_value in portfolio_calc_engine.

Property 13: Current Value computation correctness
For any outstanding principal P >= 0, annual rate R >= 0, and days N >= 0
since last event, the Current_Value SHALL equal
P + (P × (R / 36500) × N), rounded to 2 decimal places using ROUND_HALF_UP.

**Validates: Requirements 13.1, 13.2, 13.3**
"""

import pytest
from decimal import Decimal, ROUND_HALF_UP
from datetime import date, timedelta
from hypothesis import given, settings
from hypothesis import strategies as st

from backend.business_logic.portfolio_calc_engine import compute_current_value


# Strategies for generating test inputs
principal_strategy = st.decimals(
    min_value=Decimal("0.01"),
    max_value=Decimal("10000000"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

annual_rate_strategy = st.decimals(
    min_value=Decimal("0"),
    max_value=Decimal("50"),
    places=4,
    allow_nan=False,
    allow_infinity=False,
)

days_strategy = st.integers(min_value=0, max_value=3650)

# Constants
_DAILY_RATE_PRECISION = Decimal("0.0000000001")  # 10 decimal places
_MONETARY_PRECISION = Decimal("0.01")  # 2 decimal places


class TestCurrentValueComputation:
    """Property tests for compute_current_value — Property 13."""

    @given(
        P=principal_strategy,
        R=annual_rate_strategy,
        N=days_strategy,
    )
    @settings(max_examples=200)
    def test_current_value_formula_correctness(self, P: Decimal, R: Decimal, N: int):
        """
        Property 13: Current Value computation correctness
        **Validates: Requirements 13.1, 13.2, 13.3**

        For any P >= 0, R >= 0, and N days >= 0 since last event,
        Current_Value == P + (P × (R / 36500) × N) rounded to 2dp.
        """
        # Set up dates
        last_event_date = date(2024, 1, 1)
        today = last_event_date + timedelta(days=N)

        # Compute actual result
        result = compute_current_value(P, R, last_event_date, today)

        # Compute expected value using the formula from the spec
        daily_rate = (R / Decimal("36500")).quantize(
            _DAILY_RATE_PRECISION, rounding=ROUND_HALF_UP
        )
        expected = (P + (P * daily_rate * N)).quantize(
            _MONETARY_PRECISION, rounding=ROUND_HALF_UP
        )

        assert result == expected, (
            f"compute_current_value(P={P}, R={R}, last_event_date={last_event_date}, "
            f"today={today}) returned {result}, expected {expected}"
        )

    @given(
        R=annual_rate_strategy,
        N=days_strategy,
    )
    @settings(max_examples=200)
    def test_zero_principal_always_returns_zero(self, R: Decimal, N: int):
        """
        Property 13 (special case): When P is 0, result is always Decimal("0.00").
        **Validates: Requirements 13.1, 13.2, 13.3**

        When outstanding principal is zero, there is nothing to accrue interest on,
        so the current value must always be 0.00 regardless of rate or days.
        """
        last_event_date = date(2024, 1, 1)
        today = last_event_date + timedelta(days=N)

        result = compute_current_value(Decimal("0"), R, last_event_date, today)

        assert result == Decimal("0.00"), (
            f"compute_current_value(P=0, R={R}, N={N}) returned {result}, "
            f"expected Decimal('0.00')"
        )
