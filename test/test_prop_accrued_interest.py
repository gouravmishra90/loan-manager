# Feature: loan-portfolio-enhancements, Property 8: Accrued Interest Formula
"""
Property-based tests for compute_accrued_interest in portfolio_calc_engine.

**Validates: Requirements 5.2**

Property 8: Accrued Interest Formula
For any outstanding principal P > 0, daily rate DR > 0, and number of days D >= 0,
compute_accrued_interest(P, DR, D) SHALL return P x DR x D rounded to 2 decimal
places using ROUND_HALF_UP.
"""

import pytest
from decimal import Decimal, ROUND_HALF_UP
from hypothesis import given, settings
from hypothesis.strategies import decimals, integers

from backend.business_logic.portfolio_calc_engine import compute_accrued_interest


# ── Strategies ─────────────────────────────────────────────────────────────────

# Principal > 0: realistic loan amounts up to 10 million, 2dp precision
principal_strategy = decimals(
    min_value="0.01",
    max_value="10000000.00",
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# Daily rate > 0: realistic daily rates (annual 0.01% to 100% / 365)
# Range approx 0.0000000274 to 0.0027397260 with 10dp precision
daily_rate_strategy = decimals(
    min_value="0.0000000001",
    max_value="0.0100000000",
    places=10,
    allow_nan=False,
    allow_infinity=False,
)

# Days >= 0: accrual periods from 0 to 3650 days (10 years max)
days_strategy = integers(min_value=0, max_value=3650)


class TestAccruedInterestProperty:
    """Property-based tests for the accrued interest formula."""

    @given(
        principal=principal_strategy,
        daily_rate=daily_rate_strategy,
        days=days_strategy,
    )
    @settings(max_examples=200)
    def test_accrued_interest_equals_p_times_dr_times_d_rounded_half_up(
        self, principal, daily_rate, days
    ):
        """
        Property 8: compute_accrued_interest(P, DR, D) == P * DR * D rounded 2dp HALF_UP.

        **Validates: Requirements 5.2**
        """
        result = compute_accrued_interest(principal, daily_rate, days)

        # Compute expected value independently
        p = Decimal(str(principal))
        dr = Decimal(str(daily_rate))
        d = days

        expected = (p * dr * d).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        assert result == expected, (
            f"Expected {expected} but got {result} "
            f"for principal={principal}, daily_rate={daily_rate}, days={days}"
        )

    @given(
        principal=principal_strategy,
        daily_rate=daily_rate_strategy,
    )
    @settings(max_examples=100)
    def test_zero_days_returns_zero(self, principal, daily_rate):
        """
        When days=0, accrued interest should always be Decimal('0.00').

        **Validates: Requirements 5.2**
        """
        result = compute_accrued_interest(principal, daily_rate, 0)
        assert result == Decimal("0.00"), (
            f"Expected 0.00 for days=0 but got {result} "
            f"for principal={principal}, daily_rate={daily_rate}"
        )

    @given(
        principal=principal_strategy,
        daily_rate=daily_rate_strategy,
        days=days_strategy,
    )
    @settings(max_examples=100)
    def test_result_is_non_negative(self, principal, daily_rate, days):
        """
        For P > 0, DR > 0, D >= 0, the result should always be non-negative.

        **Validates: Requirements 5.2**
        """
        result = compute_accrued_interest(principal, daily_rate, days)
        assert result >= Decimal("0.00"), (
            f"Result {result} is negative for principal={principal}, "
            f"daily_rate={daily_rate}, days={days}"
        )

    @given(
        principal=principal_strategy,
        daily_rate=daily_rate_strategy,
        days=days_strategy,
    )
    @settings(max_examples=100)
    def test_result_has_two_decimal_places(self, principal, daily_rate, days):
        """
        The result should always have exactly 2 decimal places.

        **Validates: Requirements 5.2**
        """
        result = compute_accrued_interest(principal, daily_rate, days)

        # Check that quantizing to 2dp doesn't change the value
        quantized = result.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        assert result == quantized, (
            f"Result {result} is not rounded to 2dp "
            f"for principal={principal}, daily_rate={daily_rate}, days={days}"
        )
