"""
Unit tests for compute_current_value in portfolio_calc_engine.

Tests compute_current_value() per Requirements 13.1, 13.2, 13.3:
- 13.1: Current_Value = outstanding_principal + (principal × daily_rate × days_since_last_event)
- 13.2: daily_rate = annual_rate_pct / 36500
- 13.3: Dynamically computed, never persisted
"""

import pytest
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from backend.business_logic.portfolio_calc_engine import compute_current_value


class TestComputeCurrentValue:
    """Tests for compute_current_value function."""

    def test_basic_computation(self):
        """Standard case: principal with interest accrued over several days."""
        # principal=10000, rate=6.5%, 30 days
        # daily_rate = 6.5 / 36500 = 0.0001780822 (rounded to 10dp)
        # accrued = 10000 * 0.0001780822 * 30 = 53.42466...
        # current_value = 10000 + 53.42 = 10053.42 (rounded)
        result = compute_current_value(
            outstanding_principal=Decimal("10000.00"),
            annual_rate_pct=Decimal("6.5"),
            last_event_date=date(2024, 1, 1),
            today=date(2024, 1, 31),
        )
        # 30 days: 10000 * (6.5/36500) * 30 = 10000 * 0.0001780822 * 30 = 53.42
        assert result == Decimal("10053.42")

    def test_zero_principal_returns_zero(self):
        """When outstanding_principal is 0, return 0.00."""
        result = compute_current_value(
            outstanding_principal=Decimal("0"),
            annual_rate_pct=Decimal("6.5"),
            last_event_date=date(2024, 1, 1),
            today=date(2024, 2, 1),
        )
        assert result == Decimal("0.00")

    def test_negative_principal_returns_zero(self):
        """When outstanding_principal is negative, return 0.00."""
        result = compute_current_value(
            outstanding_principal=Decimal("-500.00"),
            annual_rate_pct=Decimal("6.5"),
            last_event_date=date(2024, 1, 1),
            today=date(2024, 2, 1),
        )
        assert result == Decimal("0.00")

    def test_same_day_returns_principal(self):
        """When today equals last_event_date (0 days), return principal unchanged."""
        result = compute_current_value(
            outstanding_principal=Decimal("5000.00"),
            annual_rate_pct=Decimal("6.5"),
            last_event_date=date(2024, 3, 15),
            today=date(2024, 3, 15),
        )
        assert result == Decimal("5000.00")

    def test_today_before_last_event_returns_principal(self):
        """When today is before last_event_date (negative days), return principal."""
        result = compute_current_value(
            outstanding_principal=Decimal("5000.00"),
            annual_rate_pct=Decimal("6.5"),
            last_event_date=date(2024, 3, 15),
            today=date(2024, 3, 10),
        )
        assert result == Decimal("5000.00")

    def test_one_day_accrual(self):
        """Single day of interest accrual."""
        # principal=10000, rate=6.5%, 1 day
        # daily_rate = 6.5 / 36500 = 0.0001780822
        # accrued = 10000 * 0.0001780822 * 1 = 1.78
        result = compute_current_value(
            outstanding_principal=Decimal("10000.00"),
            annual_rate_pct=Decimal("6.5"),
            last_event_date=date(2024, 6, 1),
            today=date(2024, 6, 2),
        )
        assert result == Decimal("10001.78")

    def test_zero_rate_returns_principal(self):
        """When annual_rate_pct is 0, no interest accrues."""
        result = compute_current_value(
            outstanding_principal=Decimal("10000.00"),
            annual_rate_pct=Decimal("0"),
            last_event_date=date(2024, 1, 1),
            today=date(2024, 2, 1),
        )
        assert result == Decimal("10000.00")

    def test_result_rounded_to_2dp(self):
        """Result is always rounded to 2 decimal places."""
        result = compute_current_value(
            outstanding_principal=Decimal("10000.00"),
            annual_rate_pct=Decimal("6.5"),
            last_event_date=date(2024, 1, 1),
            today=date(2024, 1, 31),
        )
        # Verify result has exactly 2 decimal places
        assert result == result.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def test_large_principal(self):
        """Works correctly with large principal values."""
        # principal=1000000, rate=5%, 90 days
        # daily_rate = 5 / 36500 = 0.0001369863
        # accrued = 1000000 * 0.0001369863 * 90 = 12328.77
        result = compute_current_value(
            outstanding_principal=Decimal("1000000.00"),
            annual_rate_pct=Decimal("5.0"),
            last_event_date=date(2024, 1, 1),
            today=date(2024, 3, 31),
        )
        assert result == Decimal("1012328.77")

    def test_today_defaults_to_current_date(self):
        """When today is None, uses date.today() for computation."""
        # We can verify it doesn't crash and returns a reasonable value
        result = compute_current_value(
            outstanding_principal=Decimal("10000.00"),
            annual_rate_pct=Decimal("6.5"),
            last_event_date=date(2020, 1, 1),
            today=None,
        )
        # Should be greater than principal since last_event_date is in the past
        assert result > Decimal("10000.00")

    def test_principal_with_cents(self):
        """Works correctly when principal has cents."""
        # principal=10000.50, rate=6.5%, 10 days
        # daily_rate = 0.0001780822
        # accrued = 10000.50 * 0.0001780822 * 10 = 17.81
        result = compute_current_value(
            outstanding_principal=Decimal("10000.50"),
            annual_rate_pct=Decimal("6.5"),
            last_event_date=date(2024, 1, 1),
            today=date(2024, 1, 11),
        )
        assert result == Decimal("10018.31")
