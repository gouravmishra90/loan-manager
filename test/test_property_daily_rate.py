# Feature: portfolio-centric-lending, Property 1: Daily rate computation precision
"""
Property-based tests for compute_daily_rate in portfolio_calc_engine.

Property 1: Daily rate computation precision
For any annual interest rate R (where R >= 0), the computed daily rate SHALL equal
R / 36500, quantized to exactly 10 decimal places using ROUND_HALF_UP.

**Validates: Requirements 3.1, 3.7**
"""

import pytest
from decimal import Decimal, ROUND_HALF_UP
from hypothesis import given, settings
from hypothesis.strategies import decimals

from backend.business_logic.portfolio_calc_engine import compute_daily_rate


# Strategy: generate annual rates R >= 0, up to 100 with 4 decimal places
annual_rate_strategy = decimals(
    min_value=0,
    max_value=100,
    places=4,
    allow_nan=False,
    allow_infinity=False,
)

_DAYS_IN_YEAR = Decimal("36500")
_DAILY_RATE_PRECISION = Decimal("0.0000000001")  # 10 decimal places


class TestDailyRateComputationPrecision:
    """Property tests for compute_daily_rate — Property 1."""

    @given(annual_rate=annual_rate_strategy)
    @settings(max_examples=200)
    def test_daily_rate_equals_rate_divided_by_36500_quantized_to_10dp(self, annual_rate: Decimal):
        """
        Property 1: Daily rate computation precision
        **Validates: Requirements 3.1, 3.7**

        For any annual rate R >= 0 (up to 4dp),
        compute_daily_rate(R) must equal R / 36500 quantized to 10dp ROUND_HALF_UP.
        """
        result = compute_daily_rate(annual_rate)
        expected = (annual_rate / _DAYS_IN_YEAR).quantize(
            _DAILY_RATE_PRECISION, rounding=ROUND_HALF_UP
        )
        assert result == expected, (
            f"compute_daily_rate({annual_rate}) returned {result}, expected {expected}"
        )

    def test_edge_case_zero_rate_returns_zero(self):
        """
        Edge case: compute_daily_rate(0) must return Decimal('0.0000000000').
        **Validates: Requirements 3.1, 3.7**
        """
        result = compute_daily_rate(Decimal("0"))
        expected = Decimal("0.0000000000")
        assert result == expected, (
            f"compute_daily_rate(0) returned {result}, expected {expected}"
        )
