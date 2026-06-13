# Feature: portfolio-centric-lending, Property 10: Portfolio tenure computation
"""
Property-based tests for compute_tenure_days in portfolio_calc_engine.

Property 10: Portfolio tenure computation
For any dates S, E where E >= S, verify compute_tenure_days(S, E) == (E - S).days;
when E < S, verify ValueError raised.

**Validates: Requirements 1.5**
"""

import pytest
from datetime import date
from hypothesis import given, settings, assume
from hypothesis.strategies import dates as st_dates

from backend.business_logic.portfolio_calc_engine import compute_tenure_days


# Strategy: generate random dates within a reasonable range
date_strategy = st_dates(min_value=date(2000, 1, 1), max_value=date(2100, 12, 31))


class TestTenureComputation:
    """Property tests for compute_tenure_days — Property 10."""

    @given(start=date_strategy, end=date_strategy)
    @settings(max_examples=200)
    def test_tenure_equals_date_difference(self, start: date, end: date):
        """
        Property 10: Portfolio tenure computation
        **Validates: Requirements 1.5**

        For any dates S, E where E >= S, compute_tenure_days(S, E) == (E - S).days.
        """
        assume(end >= start)
        result = compute_tenure_days(start, end)
        expected = (end - start).days
        assert result == expected, (
            f"compute_tenure_days({start}, {end}) returned {result}, expected {expected}"
        )

    @given(start=date_strategy, end=date_strategy)
    @settings(max_examples=200)
    def test_tenure_raises_valueerror_when_end_before_start(self, start: date, end: date):
        """
        Property 10: Portfolio tenure computation (invalid case)
        **Validates: Requirements 1.5**

        For any dates S, E where E < S, compute_tenure_days(S, E) raises ValueError.
        """
        assume(end < start)
        with pytest.raises(ValueError):
            compute_tenure_days(start, end)
