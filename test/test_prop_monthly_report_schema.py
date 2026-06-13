# Feature: loan-portfolio-enhancements, Property 18: Report Row Schema Completeness
"""
Property-based tests for report row schema completeness in the Monthly Projection Report.

**Validates: Requirements 6.3**

Property 18: Report Row Schema Completeness
- For any row in a generated Monthly Projection Report, the row SHALL contain all
  required fields: month_year, opening_balance, principal_added, principal_removed,
  interest_accrued, interest_capitalized, closing_balance, projected_future_value,
  and portfolio_maturity_date.
"""

import re
from datetime import date, timedelta
from decimal import Decimal

from hypothesis import given, settings, assume
from hypothesis.strategies import (
    composite,
    integers,
    decimals,
    lists,
    dates,
)

from backend.business_logic.portfolio_calc_engine import (
    AccrualPeriod,
    LoanSummary,
    MonthlyRow,
    generate_monthly_projection,
)


# ── Strategies ─────────────────────────────────────────────────────────────────

# Strategy for valid principal amounts
valid_principal = decimals(
    min_value=Decimal("100.00"),
    max_value=Decimal("500000.00"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# Strategy for valid annual interest rates (percentage, e.g. 5.0 means 5%)
valid_interest_rate = decimals(
    min_value=Decimal("1.00"),
    max_value=Decimal("25.00"),
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# Strategy for loan start dates within a reasonable range
valid_start_date = dates(
    min_value=date(2022, 1, 1),
    max_value=date(2024, 6, 30),
)


@composite
def loan_summary_strategy(draw):
    """Generate a valid LoanSummary with consistent dates and parameters."""
    loan_id = draw(integers(min_value=1, max_value=1000))
    principal = draw(valid_principal)
    start_date = draw(valid_start_date)
    interest_rate = draw(valid_interest_rate)

    # Maturity is 3 to 24 months after start
    term_months = draw(integers(min_value=3, max_value=24))
    maturity_date = start_date + timedelta(days=term_months * 30)

    return LoanSummary(
        loan_id=loan_id,
        principal=principal,
        start_date=start_date,
        maturity_date=maturity_date,
        interest_rate=interest_rate,
        created_at=start_date,
    )


@composite
def loan_list_strategy(draw):
    """Generate a list of 1-3 LoanSummary objects with a shared common maturity date."""
    loans = draw(lists(loan_summary_strategy(), min_size=1, max_size=3))

    # Set a common maturity date (the latest maturity among generated loans)
    common_maturity = max(loan.maturity_date for loan in loans)
    for loan in loans:
        loan.maturity_date = common_maturity

    return loans


# ── Required Fields ────────────────────────────────────────────────────────────

REQUIRED_FIELDS = [
    "month_year",
    "opening_balance",
    "principal_added",
    "principal_removed",
    "interest_accrued",
    "interest_capitalized",
    "closing_balance",
    "projected_future_value",
    "portfolio_maturity_date",
]

DECIMAL_FIELDS = [
    "opening_balance",
    "principal_added",
    "principal_removed",
    "interest_accrued",
    "interest_capitalized",
    "closing_balance",
    "projected_future_value",
]

MONTH_YEAR_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


# ── Property Test ──────────────────────────────────────────────────────────────

class TestReportRowSchemaCompleteness:
    """Property 18: Report Row Schema Completeness — Validates: Requirements 6.3"""

    @given(loans=loan_list_strategy())
    @settings(max_examples=150)
    def test_every_row_contains_all_required_fields(self, loans: list):
        """
        **Validates: Requirements 6.3**

        For every row in the generated projection, assert that:
        1. All 9 attributes exist and are not None
        2. month_year matches "YYYY-MM" format
        3. All Decimal fields have exactly 2 decimal places
        4. portfolio_maturity_date is a valid date object
        """
        common_maturity_date = loans[0].maturity_date
        earliest_start = min(loan.start_date for loan in loans)

        # Ensure maturity is after the earliest start date
        assume(common_maturity_date > earliest_start)

        # Use a current_date that is between start and maturity for a mix of
        # historical and future months
        current_date = earliest_start + timedelta(days=30)

        effective_annual_rate = loans[0].interest_rate

        # Generate projection with empty accrual ledger (tests future projection path)
        rows = generate_monthly_projection(
            borrower_id=1,
            accrual_ledger=[],
            loans=loans,
            common_maturity_date=common_maturity_date,
            current_date=current_date,
            effective_annual_rate=effective_annual_rate,
        )

        # The report must produce at least one row
        assert len(rows) > 0, "Report should generate at least one row"

        for i, row in enumerate(rows):
            # 1. All 9 attributes exist and are not None
            for field in REQUIRED_FIELDS:
                assert hasattr(row, field), (
                    f"Row {i} ({row.month_year}) is missing required field '{field}'"
                )
                value = getattr(row, field)
                assert value is not None, (
                    f"Row {i} ({row.month_year}) has None for required field '{field}'"
                )

            # 2. month_year matches "YYYY-MM" format
            assert MONTH_YEAR_PATTERN.match(row.month_year), (
                f"Row {i} month_year '{row.month_year}' does not match YYYY-MM format"
            )

            # 3. All Decimal fields have exactly 2 decimal places
            for field in DECIMAL_FIELDS:
                value = getattr(row, field)
                assert isinstance(value, Decimal), (
                    f"Row {i} field '{field}' is {type(value).__name__}, expected Decimal"
                )
                # Check exactly 2 decimal places: sign, digits, exponent
                _, digits, exponent = value.as_tuple()
                assert exponent == -2, (
                    f"Row {i} field '{field}' has {-exponent} decimal places "
                    f"(value={value}), expected exactly 2"
                )

            # 4. portfolio_maturity_date is a valid date object
            assert isinstance(row.portfolio_maturity_date, date), (
                f"Row {i} portfolio_maturity_date is {type(row.portfolio_maturity_date).__name__}, "
                f"expected date"
            )
