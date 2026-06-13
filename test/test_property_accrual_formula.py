# Feature: portfolio-centric-lending, Property 2: Interest accrual formula correctness
"""
Property-based tests for compute_accrued_interest in portfolio_calc_engine.

**Validates: Requirements 3.2, 3.6, 9.3**

Property 2: Interest accrual formula correctness
For any principal P >= 0, daily rate D, and number of days N >= 0,
compute_accrued_interest(P, D, N) == P × D × N rounded to exactly 2 decimal
places using ROUND_HALF_UP. When N = 0, accrued interest SHALL be 0.00.
"""

import pytest
from decimal import Decimal, ROUND_HALF_UP
from hypothesis import given, settings
from hypothesis.strategies import decimals, integers

from backend.business_logic.portfolio_calc_engine import compute_accrued_interest


# ── Strategies ─────────────────────────────────────────────────────────────────

# P (principal): any value >= 0 up to 10 million, 2 decimal places
principal_strategy = decimals(
    min_value=Decimal("0"),
    max_value=Decimal("10000000"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# D (daily_rate): values from 0 to 0.001 with 10 decimal places of precision
daily_rate_strategy = decimals(
    min_value=Decimal("0"),
    max_value=Decimal("0.001"),
    places=10,
    allow_nan=False,
    allow_infinity=False,
)

# N (days): integer from 0 to 3650
days_strategy = integers(min_value=0, max_value=3650)


class TestAccrualFormulaProperty:
    """Property 2: Interest accrual formula correctness."""

    @given(
        P=principal_strategy,
        D=daily_rate_strategy,
        N=days_strategy,
    )
    @settings(max_examples=200)
    def test_accrual_formula_correctness(self, P, D, N):
        """
        Property 2: compute_accrued_interest(P, D, N) == (P * D * N) rounded to
        2 decimal places using ROUND_HALF_UP.

        **Validates: Requirements 3.2, 3.6, 9.3**
        """
        result = compute_accrued_interest(P, D, N)

        expected = (P * D * N).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        assert result == expected, (
            f"Expected {expected} but got {result} "
            f"for P={P}, D={D}, N={N}"
        )

    @given(
        P=principal_strategy,
        D=daily_rate_strategy,
    )
    @settings(max_examples=200)
    def test_zero_days_always_returns_zero(self, P, D):
        """
        Property 2 (special case): When N=0, result is always Decimal("0.00").

        **Validates: Requirements 3.2, 3.6, 9.3**
        """
        result = compute_accrued_interest(P, D, 0)

        assert result == Decimal("0.00"), (
            f"Expected 0.00 for N=0 but got {result} "
            f"for P={P}, D={D}"
        )
