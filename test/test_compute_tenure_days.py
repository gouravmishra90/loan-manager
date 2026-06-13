"""
Unit tests for compute_tenure_days in portfolio_calc_engine.

Tests compute_tenure_days() per Requirement 1.5:
THE Portfolio_Engine SHALL compute Tenure dynamically as the difference
between Portfolio End Date and Portfolio Start Date.
"""

import pytest
from datetime import date

from backend.business_logic.portfolio_calc_engine import compute_tenure_days


class TestComputeTenureDays:
    """Tests for compute_tenure_days function."""

    def test_same_date_returns_zero(self):
        """When start_date equals end_date, tenure is 0 days."""
        d = date(2024, 6, 15)
        assert compute_tenure_days(d, d) == 0

    def test_one_day_tenure(self):
        """A single day difference returns 1."""
        start = date(2024, 1, 1)
        end = date(2024, 1, 2)
        assert compute_tenure_days(start, end) == 1

    def test_standard_tenure(self):
        """Standard multi-day tenure computes correctly."""
        start = date(2024, 1, 1)
        end = date(2024, 12, 31)
        # 2024 is a leap year: 366 days total, difference is 365
        assert compute_tenure_days(start, end) == 365

    def test_leap_year_crossing(self):
        """Tenure spanning Feb 29 in a leap year is computed correctly."""
        start = date(2024, 2, 28)
        end = date(2024, 3, 1)
        # Feb 28 -> Feb 29 -> Mar 1 = 2 days
        assert compute_tenure_days(start, end) == 2

    def test_multi_year_tenure(self):
        """Tenure spanning multiple years computes correctly."""
        start = date(2020, 1, 1)
        end = date(2025, 1, 1)
        # 5 years including leap years 2020 and 2024
        expected = (end - start).days
        assert compute_tenure_days(start, end) == expected

    def test_end_before_start_raises_value_error(self):
        """When end_date is before start_date, ValueError is raised."""
        start = date(2024, 6, 15)
        end = date(2024, 6, 14)

        with pytest.raises(ValueError) as exc_info:
            compute_tenure_days(start, end)

        assert "must not be before" in str(exc_info.value)

    def test_end_far_before_start_raises_value_error(self):
        """ValueError is raised even for large negative differences."""
        start = date(2025, 1, 1)
        end = date(2020, 1, 1)

        with pytest.raises(ValueError):
            compute_tenure_days(start, end)

    def test_error_message_contains_dates(self):
        """The ValueError message includes both dates for debugging."""
        start = date(2024, 3, 15)
        end = date(2024, 3, 10)

        with pytest.raises(ValueError) as exc_info:
            compute_tenure_days(start, end)

        msg = str(exc_info.value)
        assert "2024-03-15" in msg
        assert "2024-03-10" in msg
