# Feature: loan-portfolio-enhancements, Property 14: Monthly Report Row Balance Consistency
"""
Property-based tests for monthly report row balance consistency.

Property 14: Monthly Report Row Balance Consistency
For any generated Monthly Projection Report with N rows (N >= 1),
row[0].opening_balance SHALL equal 0, and for all i > 0,
row[i].opening_balance SHALL equal row[i-1].closing_balance.
Additionally, for every row, closing_balance SHALL equal
opening_balance + principal_added - principal_removed + interest_capitalized.

**Validates: Requirements 6.4, 6.5**
"""

import pytest
from decimal import Decimal, ROUND_HALF_UP
from datetime import date, timedelta
from hypothesis import given, settings, assume
from hypothesis.strategies import (
    composite,
    decimals,
    integers,
    lists,
    dates as st_dates,
)
from dateutil.relativedelta import relativedelta

from backend.business_logic.portfolio_calc_engine import (
    generate_monthly_projection,
    LoanSummary,
)


# ── Strategies ──────────────────────────────────────────────────────────────────

# Strategy: generate principals between 100 and 100000 with 2 decimal places
principal_strategy = decimals(
    min_value="100.00",
    max_value="100000.00",
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# Strategy: generate annual rates 0 < R <= 30 with up to 4 decimal places
annual_rate_strategy = decimals(
    min_value="0.5000",
    max_value="30.0000",
    places=4,
    allow_nan=False,
    allow_infinity=False,
)

# Strategy: start dates within last 2 years
start_date_strategy = st_dates(
    min_value=date.today() - timedelta(days=730),
    max_value=date.today() - timedelta(days=30),
)

# Strategy: loan term between 12 and 60 months
loan_term_strategy = integers(min_value=12, max_value=60)


@composite
def loan_summary_strategy(draw):
    """Generate a single valid LoanSummary with consistent dates."""
    principal = draw(principal_strategy)
    start_dt = draw(start_date_strategy)
    term_months = draw(loan_term_strategy)
    rate = draw(annual_rate_strategy)

    maturity_dt = start_dt + relativedelta(months=term_months)

    # Use a unique loan_id based on draw order (will be overwritten per list)
    return LoanSummary(
        loan_id=1,
        principal=principal,
        start_date=start_dt,
        maturity_date=maturity_dt,
        interest_rate=rate,
        created_at=start_dt,
    )


@composite
def loan_list_strategy(draw):
    """Generate a list of 1-5 LoanSummary objects with unique IDs and a shared maturity date."""
    loan_list = draw(
        lists(loan_summary_strategy(), min_size=1, max_size=5)
    )

    # Assign unique loan_ids
    for i, loan in enumerate(loan_list):
        loan.loan_id = i + 1

    # Use the latest maturity date as common_maturity_date (per requirement 4)
    common_maturity = max(loan.maturity_date for loan in loan_list)

    # Update all loans to share this common maturity date
    for loan in loan_list:
        loan.maturity_date = common_maturity

    return loan_list, common_maturity


class TestMonthlyReportRowBalanceConsistency:
    """Property tests for monthly report row balance consistency — Property 14."""

    @given(data=loan_list_strategy(), rate=annual_rate_strategy)
    @settings(max_examples=150)
    def test_first_row_opening_balance_is_zero(self, data, rate: Decimal):
        """
        Property 14: Monthly Report Row Balance Consistency
        **Validates: Requirements 6.4, 6.5**

        The first row's opening_balance must be zero.
        """
        loans, common_maturity = data
        current_date = date.today()

        # Ensure common_maturity is in the future
        assume(common_maturity > current_date)

        rows = generate_monthly_projection(
            borrower_id=1,
            accrual_ledger=[],
            loans=loans,
            common_maturity_date=common_maturity,
            current_date=current_date,
            effective_annual_rate=rate,
        )

        assume(len(rows) >= 1)

        assert rows[0].opening_balance == Decimal("0.00"), (
            f"First row opening_balance is {rows[0].opening_balance}, expected 0.00"
        )

    @given(data=loan_list_strategy(), rate=annual_rate_strategy)
    @settings(max_examples=150)
    def test_opening_balance_equals_previous_closing_balance(self, data, rate: Decimal):
        """
        Property 14: Monthly Report Row Balance Consistency
        **Validates: Requirements 6.4, 6.5**

        For all i > 0, row[i].opening_balance must equal row[i-1].closing_balance.
        """
        loans, common_maturity = data
        current_date = date.today()

        # Ensure common_maturity is in the future
        assume(common_maturity > current_date)

        rows = generate_monthly_projection(
            borrower_id=1,
            accrual_ledger=[],
            loans=loans,
            common_maturity_date=common_maturity,
            current_date=current_date,
            effective_annual_rate=rate,
        )

        assume(len(rows) >= 2)

        for i in range(1, len(rows)):
            assert rows[i].opening_balance == rows[i - 1].closing_balance, (
                f"Row {i} opening_balance ({rows[i].opening_balance}) != "
                f"row {i-1} closing_balance ({rows[i-1].closing_balance})"
            )

    @given(data=loan_list_strategy(), rate=annual_rate_strategy)
    @settings(max_examples=150)
    def test_closing_balance_formula(self, data, rate: Decimal):
        """
        Property 14: Monthly Report Row Balance Consistency
        **Validates: Requirements 6.4, 6.5**

        For every row, closing_balance must equal:
        opening_balance + principal_added - principal_removed + interest_capitalized
        """
        loans, common_maturity = data
        current_date = date.today()

        # Ensure common_maturity is in the future
        assume(common_maturity > current_date)

        rows = generate_monthly_projection(
            borrower_id=1,
            accrual_ledger=[],
            loans=loans,
            common_maturity_date=common_maturity,
            current_date=current_date,
            effective_annual_rate=rate,
        )

        assume(len(rows) >= 1)

        for i, row in enumerate(rows):
            expected_closing = (
                row.opening_balance
                + row.principal_added
                - row.principal_removed
                + row.interest_capitalized
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

            assert row.closing_balance == expected_closing, (
                f"Row {i} ({row.month_year}): closing_balance ({row.closing_balance}) != "
                f"opening ({row.opening_balance}) + added ({row.principal_added}) "
                f"- removed ({row.principal_removed}) + capitalized ({row.interest_capitalized}) "
                f"= {expected_closing}"
            )
