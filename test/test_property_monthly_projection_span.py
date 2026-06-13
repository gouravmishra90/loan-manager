# Feature: portfolio-centric-lending, Property 7: Monthly projection report date span
"""
Property-based tests for generate_monthly_projection date span in portfolio_calc_engine.

Property 7: Monthly projection report date span
For any portfolio with start date S and end date E, the monthly projection report
SHALL contain exactly the number of calendar months spanning from (first day of
month containing S) through (last day of month containing E), inclusive.

**Validates: Requirements 7.2**
"""

from datetime import date, timedelta
from decimal import Decimal

from hypothesis import given, settings, assume
from hypothesis import strategies as st

from backend.business_logic.portfolio_calc_engine import (
    generate_monthly_projection,
    LoanSummary,
)


# Strategy: generate random dates within a reasonable range
date_strategy = st.dates(min_value=date(2020, 1, 1), max_value=date(2030, 12, 31))


def _count_calendar_months(start_date: date, end_date: date) -> int:
    """
    Count the number of calendar months from the first day of the month
    containing start_date through the last day of the month containing end_date.

    This is computed as: (end_year * 12 + end_month) - (start_year * 12 + start_month) + 1
    """
    start_months = start_date.year * 12 + start_date.month
    end_months = end_date.year * 12 + end_date.month
    return end_months - start_months + 1


class TestMonthlyProjectionDateSpan:
    """Property tests for monthly projection report date span — Property 7."""

    @given(start_date=date_strategy, end_date=date_strategy)
    @settings(max_examples=100)
    def test_projection_contains_exact_calendar_month_count(
        self, start_date: date, end_date: date
    ):
        """
        Property 7: Monthly projection report date span
        **Validates: Requirements 7.2**

        For any start date S and end date E (at least 1 month apart), verify
        the report contains exactly the correct number of calendar months from
        first_day_of_month(S) through last_day_of_month(E).
        """
        # Ensure end_date is at least ~1 month after start_date
        assume(end_date > start_date + timedelta(days=28))

        # Create a minimal LoanSummary with the generated dates
        loan = LoanSummary(
            loan_id=1,
            principal=Decimal("10000.00"),
            start_date=start_date,
            maturity_date=end_date,
            interest_rate=Decimal("6.5"),
            created_at=start_date,
        )

        # Call generate_monthly_projection with empty accrual_ledger
        rows = generate_monthly_projection(
            borrower_id=1,
            accrual_ledger=[],
            loans=[loan],
            common_maturity_date=end_date,
            current_date=start_date,  # treat all months as future
            effective_annual_rate=Decimal("6.5"),
            portfolio_events=None,
        )

        # Compute expected number of calendar months
        expected_month_count = _count_calendar_months(start_date, end_date)

        assert len(rows) == expected_month_count, (
            f"Expected {expected_month_count} months for start={start_date}, "
            f"end={end_date}, but got {len(rows)} rows"
        )
