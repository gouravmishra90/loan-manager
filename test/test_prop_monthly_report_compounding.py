# Feature: loan-portfolio-enhancements, Property 16: Future Projection Compounding
"""
Property-based tests for future projection compounding in generate_monthly_projection.

Property 16: Future Projection Compounding
For any future month in the Monthly Projection Report (months entirely after the
current date), given no additional contributions or repayments, the month's
`interest_capitalized` SHALL equal the daily pro-rata compounded interest on the
`opening_balance` for the exact number of days in that calendar month.

**Validates: Requirements 6.8**
"""

import calendar
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

import pytest
from hypothesis import given, settings, assume
from hypothesis.strategies import (
    composite,
    integers,
    decimals,
    lists,
    dates,
)

from backend.business_logic.portfolio_calc_engine import (
    compute_accrued_interest,
    compute_daily_rate,
    generate_monthly_projection,
    LoanSummary,
    AccrualPeriod,
    MonthlyRow,
)


# ── Strategies ──────────────────────────────────────────────────────────────────

# Annual rate between 1% and 30% with up to 4 decimal places
annual_rate_strategy = decimals(
    min_value="1.0000",
    max_value="30.0000",
    places=4,
    allow_nan=False,
    allow_infinity=False,
)

# Loan principal between 1000 and 500000
principal_strategy = decimals(
    min_value="1000.00",
    max_value="500000.00",
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# Maturity offset in months from loan start (12 to 24 months)
maturity_months_strategy = integers(min_value=12, max_value=24)

# Loan start offset in months from today (3 to 6 months in the future)
start_offset_months_strategy = integers(min_value=3, max_value=6)


@composite
def future_loan_scenario(draw):
    """
    Generate a scenario where all months in the projection are future months.

    Strategy: Create 1-2 loans with start_dates in the future (3-6 months from now)
    and maturity 12-24 months after start. Set current_date = today so generated
    months after today are all future.
    """
    today = date.today()

    # Generate 1 loan with future start date
    start_offset = draw(start_offset_months_strategy)
    principal = draw(principal_strategy)
    annual_rate = draw(annual_rate_strategy)
    maturity_months = draw(maturity_months_strategy)

    # Compute start_date (offset months from today)
    start_year = today.year + (today.month + start_offset - 1) // 12
    start_month = (today.month + start_offset - 1) % 12 + 1
    start_date = date(start_year, start_month, 1)

    # Compute maturity_date
    mat_year = start_date.year + (start_date.month + maturity_months - 1) // 12
    mat_month = (start_date.month + maturity_months - 1) % 12 + 1
    _, last_day = calendar.monthrange(mat_year, mat_month)
    maturity_date = date(mat_year, mat_month, last_day)

    loan = LoanSummary(
        loan_id=1,
        principal=principal,
        start_date=start_date,
        maturity_date=maturity_date,
        interest_rate=annual_rate,
        created_at=today,
    )

    return {
        "loans": [loan],
        "current_date": today,
        "common_maturity_date": maturity_date,
        "effective_annual_rate": annual_rate,
    }


# ── Tests ───────────────────────────────────────────────────────────────────────

class TestFutureProjectionCompounding:
    """Property tests for future projection compounding — Property 16."""

    @given(scenario=future_loan_scenario())
    @settings(max_examples=150)
    def test_future_month_interest_capitalized_equals_pro_rata_compounded(self, scenario):
        """
        Property 16: Future Projection Compounding
        **Validates: Requirements 6.8**

        For future months (month_start > current_date), interest_capitalized equals
        compute_accrued_interest(opening_balance + principal_added, daily_rate, days_in_month)
        where days_in_month = (month_end - month_start).days + 1.
        """
        loans = scenario["loans"]
        current_date = scenario["current_date"]
        common_maturity_date = scenario["common_maturity_date"]
        effective_annual_rate = scenario["effective_annual_rate"]

        # Generate the monthly projection
        rows = generate_monthly_projection(
            borrower_id=1,
            accrual_ledger=[],
            loans=loans,
            common_maturity_date=common_maturity_date,
            current_date=current_date,
            effective_annual_rate=effective_annual_rate,
        )

        # Compute daily rate for verification
        daily_rate = compute_daily_rate(effective_annual_rate)

        # Filter to only future months (month_start > current_date)
        # A month is "fully future" when its start is after current_date.
        # The month_year field is "YYYY-MM", and the month starts on day 1.
        future_rows_found = False
        for row in rows:
            # Parse month_year to get month boundaries
            year, month = map(int, row.month_year.split("-"))
            month_start = date(year, month, 1)
            _, last_day = calendar.monthrange(year, month)
            month_end = date(year, month, last_day)

            # Only check fully future months
            if month_start <= current_date:
                continue

            future_rows_found = True

            # Days in this calendar month
            days_in_month = (month_end - month_start).days + 1

            # The base for compounding is opening_balance + principal_added - principal_removed
            base = row.opening_balance + row.principal_added - row.principal_removed

            # Expected interest_capitalized using the same formula as the engine
            if base > Decimal("0"):
                expected_interest = compute_accrued_interest(base, daily_rate, days_in_month)
            else:
                expected_interest = Decimal("0.00")

            assert row.interest_capitalized == expected_interest, (
                f"Month {row.month_year}: interest_capitalized={row.interest_capitalized}, "
                f"expected={expected_interest} "
                f"(base={base}, daily_rate={daily_rate}, days={days_in_month})"
            )

        # Ensure we actually checked at least one future month
        assert future_rows_found, (
            "No future months found in the projection — test setup error"
        )
