# Feature: loan-portfolio-enhancements, Property 17: Report Date Range Correctness
"""
Property-based tests for generate_monthly_projection date range in portfolio_calc_engine.

Property 17: Report Date Range Correctness
For any borrower with active loans, the generated Monthly Projection Report
SHALL start at the first day of the month containing min(start_date) across
all the borrower's non-deleted loans, and SHALL end at the last day of the
month containing the borrower's common_maturity_date.

**Validates: Requirements 6.2**
"""

import calendar
from datetime import date, timedelta
from decimal import Decimal

from hypothesis import given, settings, assume
from hypothesis.strategies import (
    composite,
    dates,
    integers,
    lists,
    decimals,
)

from backend.business_logic.portfolio_calc_engine import (
    generate_monthly_projection,
    LoanSummary,
    AccrualPeriod,
)


# ── Strategies ──────────────────────────────────────────────────────────────────

# Reasonable date range for loans: 2015-01-01 to 2035-12-31
_MIN_DATE = date(2015, 1, 1)
_MAX_DATE = date(2035, 12, 31)

loan_start_dates = dates(min_value=_MIN_DATE, max_value=date(2030, 12, 31))


@composite
def loan_summary_strategy(draw, start_date=None):
    """Generate a LoanSummary with a given or random start_date."""
    if start_date is None:
        start_date = draw(loan_start_dates)

    # Principal between 1000 and 500000 (as integer cents, converted to Decimal)
    principal_cents = draw(integers(min_value=100000, max_value=50000000))
    principal = Decimal(principal_cents) / Decimal("100")

    # Interest rate between 1% and 30% with up to 2 decimal places
    rate_basis = draw(integers(min_value=100, max_value=3000))
    interest_rate = Decimal(rate_basis) / Decimal("100")

    # Maturity date: 30 to 3650 days after start_date
    days_to_maturity = draw(integers(min_value=30, max_value=3650))
    maturity_date = start_date + timedelta(days=days_to_maturity)

    # Ensure maturity_date doesn't exceed our max
    assume(maturity_date <= _MAX_DATE)

    loan_id = draw(integers(min_value=1, max_value=10000))

    return LoanSummary(
        loan_id=loan_id,
        principal=principal,
        start_date=start_date,
        maturity_date=maturity_date,
        interest_rate=interest_rate,
        created_at=start_date,
    )


@composite
def loans_with_maturity(draw):
    """
    Generate a list of 1-4 LoanSummary objects with varying start_dates
    and a common_maturity_date that is on or after the latest individual maturity.
    """
    loan_list = draw(lists(loan_summary_strategy(), min_size=1, max_size=4))

    # common_maturity_date: the latest maturity across all loans
    # (may extend further, but at minimum equals max maturity)
    max_maturity = max(loan.maturity_date for loan in loan_list)
    # Optionally add 0-365 days beyond max maturity
    extra_days = draw(integers(min_value=0, max_value=365))
    common_maturity_date = max_maturity + timedelta(days=extra_days)

    assume(common_maturity_date <= _MAX_DATE)

    return loan_list, common_maturity_date


# ── Helpers ─────────────────────────────────────────────────────────────────────

def first_day_of_month(d: date) -> date:
    """Return the first day of the month containing date d."""
    return d.replace(day=1)


def last_day_of_month(d: date) -> date:
    """Return the last day of the month containing date d."""
    _, last_day = calendar.monthrange(d.year, d.month)
    return d.replace(day=last_day)


# ── Property Tests ──────────────────────────────────────────────────────────────

class TestReportDateRangeCorrectness:
    """Property tests for report date range — Property 17."""

    @given(data=loans_with_maturity())
    @settings(max_examples=200)
    def test_first_row_month_matches_earliest_loan_start(self, data):
        """
        Property 17: Report Date Range Correctness (start boundary)
        **Validates: Requirements 6.2**

        The first row's month_year must correspond to the month of the
        earliest loan start_date across all non-deleted loans.
        """
        loans, common_maturity_date = data

        # Use a current_date that is before common_maturity_date
        # so there are both historical and future months.
        current_date = min(loan.start_date for loan in loans)

        # Call generate_monthly_projection with empty ledger
        rows = generate_monthly_projection(
            borrower_id=1,
            accrual_ledger=[],
            loans=loans,
            common_maturity_date=common_maturity_date,
            current_date=current_date,
            effective_annual_rate=Decimal("10.0"),
        )

        assert len(rows) > 0, "Report should contain at least one row"

        # Expected first month: month of min(start_date)
        earliest_start = min(loan.start_date for loan in loans)
        expected_first_month = f"{earliest_start.year}-{earliest_start.month:02d}"

        assert rows[0].month_year == expected_first_month, (
            f"First row month_year is {rows[0].month_year}, "
            f"expected {expected_first_month} "
            f"(earliest loan start_date: {earliest_start})"
        )

    @given(data=loans_with_maturity())
    @settings(max_examples=200)
    def test_last_row_month_matches_common_maturity_date(self, data):
        """
        Property 17: Report Date Range Correctness (end boundary)
        **Validates: Requirements 6.2**

        The last row's month_year must correspond to the month of the
        common_maturity_date.
        """
        loans, common_maturity_date = data

        # Use a current_date before the earliest start to make all months future
        current_date = min(loan.start_date for loan in loans)

        rows = generate_monthly_projection(
            borrower_id=1,
            accrual_ledger=[],
            loans=loans,
            common_maturity_date=common_maturity_date,
            current_date=current_date,
            effective_annual_rate=Decimal("10.0"),
        )

        assert len(rows) > 0, "Report should contain at least one row"

        # Expected last month: month of common_maturity_date
        expected_last_month = f"{common_maturity_date.year}-{common_maturity_date.month:02d}"

        assert rows[-1].month_year == expected_last_month, (
            f"Last row month_year is {rows[-1].month_year}, "
            f"expected {expected_last_month} "
            f"(common_maturity_date: {common_maturity_date})"
        )

    @given(data=loans_with_maturity())
    @settings(max_examples=200)
    def test_report_spans_complete_month_range(self, data):
        """
        Property 17: Report Date Range Correctness (completeness)
        **Validates: Requirements 6.2**

        The report must contain exactly one row per calendar month from
        the month of min(start_date) through the month of common_maturity_date,
        with no gaps or duplicates.
        """
        loans, common_maturity_date = data

        current_date = min(loan.start_date for loan in loans)

        rows = generate_monthly_projection(
            borrower_id=1,
            accrual_ledger=[],
            loans=loans,
            common_maturity_date=common_maturity_date,
            current_date=current_date,
            effective_annual_rate=Decimal("10.0"),
        )

        assert len(rows) > 0, "Report should contain at least one row"

        # Calculate expected number of months
        earliest_start = min(loan.start_date for loan in loans)
        start_month = first_day_of_month(earliest_start)
        end_month = first_day_of_month(common_maturity_date)

        # Count months from start to end inclusive
        expected_months = []
        current = start_month
        while current <= end_month:
            expected_months.append(f"{current.year}-{current.month:02d}")
            # Advance to next month
            if current.month == 12:
                current = date(current.year + 1, 1, 1)
            else:
                current = date(current.year, current.month + 1, 1)

        actual_months = [row.month_year for row in rows]

        assert actual_months == expected_months, (
            f"Report months mismatch.\n"
            f"Expected {len(expected_months)} months: {expected_months[:3]}...{expected_months[-3:]}\n"
            f"Got {len(actual_months)} months: {actual_months[:3]}...{actual_months[-3:]}"
        )
