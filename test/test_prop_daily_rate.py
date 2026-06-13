# Feature: loan-portfolio-enhancements, Property 7: Daily Rate Formula
"""
Property-based tests for compute_daily_rate in portfolio_calc_engine.

Property 7: Daily Rate Formula
For any annual interest rate R (where 0 < R <= 100, expressed as a percentage
with up to 4 decimal places), compute_daily_rate(R) SHALL return R / 36500
with at least 10 decimal places of precision.

**Validates: Requirements 5.1**
"""

import pytest
from decimal import Decimal, ROUND_HALF_UP
from hypothesis import given, settings
from hypothesis.strategies import decimals

from backend.business_logic.portfolio_calc_engine import compute_daily_rate


# Strategy: generate annual rates 0 < R <= 100 with up to 4 decimal places
annual_rate_strategy = decimals(
    min_value="0.0001",
    max_value="100.0000",
    places=4,
    allow_nan=False,
    allow_infinity=False,
)

_DAYS_IN_YEAR = Decimal("36500")
_DAILY_RATE_PRECISION = Decimal("0.0000000001")  # 10 decimal places


class TestDailyRateFormula:
    """Property tests for compute_daily_rate — Property 7."""

    @given(annual_rate=annual_rate_strategy)
    @settings(max_examples=200)
    def test_daily_rate_equals_rate_divided_by_36500(self, annual_rate: Decimal):
        """
        Property 7: Daily Rate Formula
        **Validates: Requirements 5.1**

        For any annual rate R (0 < R <= 100, up to 4dp),
        compute_daily_rate(R) must equal R / 36500 quantized to 10dp ROUND_HALF_UP.
        """
        result = compute_daily_rate(annual_rate)
        expected = (annual_rate / _DAYS_IN_YEAR).quantize(
            _DAILY_RATE_PRECISION, rounding=ROUND_HALF_UP
        )
        assert result == expected, (
            f"compute_daily_rate({annual_rate}) returned {result}, expected {expected}"
        )

    @given(annual_rate=annual_rate_strategy)
    @settings(max_examples=200)
    def test_daily_rate_has_10_decimal_places(self, annual_rate: Decimal):
        """
        **Validates: Requirements 5.1**

        The result must be quantized to exactly 10 decimal places.
        """
        result = compute_daily_rate(annual_rate)
        # Verify result has at most 10 decimal places
        assert result == result.quantize(_DAILY_RATE_PRECISION), (
            f"compute_daily_rate({annual_rate}) = {result} is not quantized to 10dp"
        )

    @given(annual_rate=annual_rate_strategy)
    @settings(max_examples=200)
    def test_daily_rate_is_positive(self, annual_rate: Decimal):
        """
        **Validates: Requirements 5.1**

        For any positive annual rate, the daily rate must be positive.
        """
        result = compute_daily_rate(annual_rate)
        assert result > Decimal("0"), (
            f"compute_daily_rate({annual_rate}) = {result}, expected positive"
        )
