"""
Unit tests for overpayment rejection logic in portfolio_calc_engine.

Tests validate_repayment() and OverpaymentError per Requirement 5.11:
IF a repayment amount exceeds the current outstanding principal plus accrued interest,
THEN the Portfolio_Calculation_Engine SHALL reject the transaction and return an error
indicating the maximum allowable repayment amount.
"""

import pytest
from decimal import Decimal

from backend.business_logic.portfolio_calc_engine import (
    validate_repayment,
    OverpaymentError,
)


class TestValidateRepayment:
    """Tests for validate_repayment function."""

    def test_exact_repayment_allowed(self):
        """Repayment exactly equal to principal + interest should pass."""
        principal = Decimal("1000.00")
        accrued_interest = Decimal("50.00")
        repayment = Decimal("1050.00")

        # Should not raise
        validate_repayment(principal, accrued_interest, repayment)

    def test_partial_repayment_allowed(self):
        """Repayment less than principal + interest should pass."""
        principal = Decimal("1000.00")
        accrued_interest = Decimal("50.00")
        repayment = Decimal("500.00")

        # Should not raise
        validate_repayment(principal, accrued_interest, repayment)

    def test_overpayment_rejected(self):
        """Repayment exceeding principal + interest should raise OverpaymentError."""
        principal = Decimal("1000.00")
        accrued_interest = Decimal("50.00")
        repayment = Decimal("1050.01")

        with pytest.raises(OverpaymentError) as exc_info:
            validate_repayment(principal, accrued_interest, repayment)

        error = exc_info.value
        assert error.max_allowable == Decimal("1050.00")
        assert error.repayment_amount == Decimal("1050.01")

    def test_overpayment_error_message_includes_max_amount(self):
        """Error message should indicate the maximum allowable repayment."""
        principal = Decimal("5000.00")
        accrued_interest = Decimal("123.45")
        repayment = Decimal("6000.00")

        with pytest.raises(OverpaymentError) as exc_info:
            validate_repayment(principal, accrued_interest, repayment)

        error = exc_info.value
        assert "5123.45" in error.message
        assert error.max_allowable == Decimal("5123.45")

    def test_zero_interest_repayment_at_principal(self):
        """When interest is zero, max repayment equals principal."""
        principal = Decimal("2000.00")
        accrued_interest = Decimal("0.00")
        repayment = Decimal("2000.00")

        # Should not raise
        validate_repayment(principal, accrued_interest, repayment)

    def test_zero_interest_overpayment_rejected(self):
        """When interest is zero, any amount over principal is rejected."""
        principal = Decimal("2000.00")
        accrued_interest = Decimal("0.00")
        repayment = Decimal("2000.01")

        with pytest.raises(OverpaymentError) as exc_info:
            validate_repayment(principal, accrued_interest, repayment)

        assert exc_info.value.max_allowable == Decimal("2000.00")

    def test_zero_principal_with_interest(self):
        """When principal is zero, max repayment equals accrued interest only."""
        principal = Decimal("0.00")
        accrued_interest = Decimal("25.50")
        repayment = Decimal("25.51")

        with pytest.raises(OverpaymentError) as exc_info:
            validate_repayment(principal, accrued_interest, repayment)

        assert exc_info.value.max_allowable == Decimal("25.50")

    def test_small_overpayment_by_one_cent(self):
        """Even a single cent over the limit should be rejected."""
        principal = Decimal("100.00")
        accrued_interest = Decimal("5.99")
        repayment = Decimal("106.00")

        with pytest.raises(OverpaymentError) as exc_info:
            validate_repayment(principal, accrued_interest, repayment)

        assert exc_info.value.max_allowable == Decimal("105.99")

    def test_repayment_of_zero_allowed(self):
        """A zero repayment should always be valid."""
        principal = Decimal("1000.00")
        accrued_interest = Decimal("50.00")
        repayment = Decimal("0.00")

        # Should not raise
        validate_repayment(principal, accrued_interest, repayment)


class TestOverpaymentError:
    """Tests for OverpaymentError exception class."""

    def test_error_attributes(self):
        """OverpaymentError stores repayment_amount and max_allowable."""
        error = OverpaymentError(
            repayment_amount=Decimal("500.00"),
            max_allowable=Decimal("400.00"),
        )
        assert error.repayment_amount == Decimal("500.00")
        assert error.max_allowable == Decimal("400.00")

    def test_error_inherits_from_exception(self):
        """OverpaymentError is an Exception."""
        error = OverpaymentError(
            repayment_amount=Decimal("500.00"),
            max_allowable=Decimal("400.00"),
        )
        assert isinstance(error, Exception)

    def test_error_custom_message(self):
        """OverpaymentError accepts a custom message."""
        custom_msg = "Custom overpayment message"
        error = OverpaymentError(
            repayment_amount=Decimal("500.00"),
            max_allowable=Decimal("400.00"),
            message=custom_msg,
        )
        assert error.message == custom_msg
        assert str(error) == custom_msg
