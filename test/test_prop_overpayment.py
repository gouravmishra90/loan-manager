# Feature: loan-portfolio-enhancements, Property 13: Overpayment Rejection
"""
Property-based tests for validate_repayment in portfolio_calc_engine.

Property 13: Overpayment Rejection
For any outstanding principal P and accrued interest I, and any repayment
amount R where R > P + I, the Portfolio Calculation Engine SHALL reject the
transaction with an error indicating the maximum allowable repayment amount (P + I).

**Validates: Requirements 5.11**
"""

import pytest
from decimal import Decimal, ROUND_HALF_UP
from hypothesis import given, settings, assume
from hypothesis.strategies import decimals, composite

from backend.business_logic.portfolio_calc_engine import (
    validate_repayment,
    OverpaymentError,
)

_MONETARY_PRECISION = Decimal("0.01")

# Strategy: principal > 0 (up to 2dp, reasonable loan amounts)
principal_strategy = decimals(
    min_value="0.01",
    max_value="10000000.00",
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# Strategy: accrued interest >= 0 (up to 2dp)
interest_strategy = decimals(
    min_value="0.00",
    max_value="1000000.00",
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# Strategy: small positive overage to add on top of max_allowable
overage_strategy = decimals(
    min_value="0.01",
    max_value="1000000.00",
    places=2,
    allow_nan=False,
    allow_infinity=False,
)


class TestOverpaymentRejection:
    """Property tests for validate_repayment — Property 13: Overpayment Rejection."""

    @given(
        principal=principal_strategy,
        interest=interest_strategy,
        overage=overage_strategy,
    )
    @settings(max_examples=200)
    def test_overpayment_raises_error_with_correct_max(
        self, principal: Decimal, interest: Decimal, overage: Decimal
    ):
        """
        Property 13: Overpayment Rejection
        **Validates: Requirements 5.11**

        For any P > 0, I >= 0, and R > P + I, validate_repayment must raise
        OverpaymentError with max_allowable == (P + I) quantized to 2dp HALF_UP.
        """
        max_allowable = (principal + interest).quantize(
            _MONETARY_PRECISION, rounding=ROUND_HALF_UP
        )
        repayment = max_allowable + overage

        with pytest.raises(OverpaymentError) as exc_info:
            validate_repayment(principal, interest, repayment)

        error = exc_info.value
        assert error.max_allowable == max_allowable, (
            f"Expected max_allowable={max_allowable}, got {error.max_allowable} "
            f"(P={principal}, I={interest}, R={repayment})"
        )
        assert error.repayment_amount == repayment, (
            f"Expected repayment_amount={repayment}, got {error.repayment_amount}"
        )

    @given(
        principal=principal_strategy,
        interest=interest_strategy,
    )
    @settings(max_examples=200)
    def test_repayment_at_or_below_max_does_not_raise(
        self, principal: Decimal, interest: Decimal
    ):
        """
        Inverse property: when R <= P + I, no exception is raised.
        **Validates: Requirements 5.11**

        For any P > 0 and I >= 0, repaying exactly P + I (or less) must succeed.
        """
        max_allowable = (principal + interest).quantize(
            _MONETARY_PRECISION, rounding=ROUND_HALF_UP
        )

        # Test exact max repayment — should not raise
        validate_repayment(principal, interest, max_allowable)

    @given(
        principal=principal_strategy,
        interest=interest_strategy,
    )
    @settings(max_examples=100)
    def test_partial_repayment_does_not_raise(
        self, principal: Decimal, interest: Decimal
    ):
        """
        Inverse property: partial repayment (half of max) does not raise.
        **Validates: Requirements 5.11**
        """
        max_allowable = (principal + interest).quantize(
            _MONETARY_PRECISION, rounding=ROUND_HALF_UP
        )
        # Use half the max (floored to 2dp), at minimum 0.01
        partial = (max_allowable / Decimal("2")).quantize(
            _MONETARY_PRECISION, rounding=ROUND_HALF_UP
        )
        assume(partial > Decimal("0"))

        # Should not raise
        validate_repayment(principal, interest, partial)
