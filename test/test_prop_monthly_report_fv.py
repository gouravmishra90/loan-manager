# Feature: loan-portfolio-enhancements, Property 15: Report Projected Future Value
"""
Property-based tests for projected_future_value in generate_monthly_projection.

Property 15: Report Projected Future Value
For any monthly report row with closing_balance CB > 0, an effective annual rate R,
and remaining days RD from the row's month-end to the common_maturity_date, the row's
projected_future_value SHALL equal CB × (1 + R/36500)^RD, rounded to 2 decimal places.

When month_end >= common_maturity_date, projected_future_value = closing_balance.

**Validates: Requirements 6.6**
"""

import calendar
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

import pytest
from hypothesis import given, settings, assume
from hypothesis.strategies import (
    integers,
    decimals,
    composite,
    lists,
    just,
)

from backend.business_logic.portfolio_calc_engine import (
    generate_monthly_projection,
    compute_daily_rate,
    LoanSummary,
    AccrualPeriod,
)


_MONETARY_PRECISION = Decimal("0.01")
_DAILY_RATE_PRECISION = Decimal("0.0000000001")


def _last_day_of_month(d: date) -> date:
    """Return the last day of the month containing date d."""
    _, last_day = calendar.monthrange(d.year, d.month)
    return d.replace(day=last_day)


def _expected_future_value(
    closing_balance: Decimal, annual_rate_pct: Decimal, month_end: date, maturity_date: date
) -> Decimal:
    """
    Compute the expected projected_future_value using the formula:
    CB × (1 + R/36500)^RD rounded to 2dp.

    If month_end >= maturity_date, returns closing_balance rounded to 2dp.
    """
    if month_end >= maturity_date:
        return closing_balance.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP)

    remaining_days = (maturity_date - month_end).days
    daily_rate = compute_daily_rate(annual_rate_pct)

    if daily_rate == Decimal("0"):
        return closing_balance.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP)

    growth_factor = (Decimal("1") + daily_rate) ** remaining_days
    fv = closing_balance * growth_factor
    return fv.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP)


@composite
def loan_set_strategy(draw):
    """
    Generate a set of 1-3 loans with:
    - start_dates in the past (1-12 months ago)
    - a common maturity date 12-36 months in the future
    - valid principal and interest rate
    """
    current_date = date.today()

    # Number of loans: 1-3
    num_loans = draw(integers(min_value=1, max_value=3))

    # Maturity: 12-36 months from now
    maturity_months_ahead = draw(integers(min_value=12, max_value=36))
    maturity_date = date(
        current_date.year + (current_date.month + maturity_months_ahead - 1) // 12,
        (current_date.month + maturity_months_ahead - 1) % 12 + 1,
        15,  # Use 15th to avoid end-of-month issues
    )

    # Effective annual rate: between 1% and 30% with up to 4dp
    annual_rate = draw(
        decimals(min_value="1.0000", max_value="30.0000", places=4, allow_nan=False, allow_infinity=False)
    )

    loans = []
    for i in range(num_loans):
        # Start date: 1-12 months in the past
        months_back = draw(integers(min_value=1, max_value=12))
        start_year = current_date.year + (current_date.month - months_back - 1) // 12
        start_month = (current_date.month - months_back - 1) % 12 + 1
        start_date = date(start_year, start_month, min(15, 28))

        # Principal: between 1000 and 100000
        principal = draw(
            decimals(min_value="1000.00", max_value="100000.00", places=2, allow_nan=False, allow_infinity=False)
        )

        loans.append(
            LoanSummary(
                loan_id=i + 1,
                principal=principal,
                start_date=start_date,
                maturity_date=maturity_date,
                interest_rate=annual_rate,
                created_at=start_date,
            )
        )

    return loans, maturity_date, annual_rate, current_date


class TestReportProjectedFutureValue:
    """Property tests for projected_future_value — Property 15."""

    @given(data=loan_set_strategy())
    @settings(max_examples=100)
    def test_projected_future_value_formula(self, data):
        """
        Property 15: Report Projected Future Value
        **Validates: Requirements 6.6**

        For each row with closing_balance > 0, assert projected_future_value equals
        CB × (1 + R/36500)^RD rounded to 2dp, where RD is remaining days from
        the row's month-end to common_maturity_date.

        When month_end >= common_maturity_date, projected_future_value = closing_balance.
        """
        loans, common_maturity_date, annual_rate, current_date = data

        # Use empty accrual_ledger (only future projection)
        accrual_ledger = []

        rows = generate_monthly_projection(
            borrower_id=1,
            accrual_ledger=accrual_ledger,
            loans=loans,
            common_maturity_date=common_maturity_date,
            current_date=current_date,
            effective_annual_rate=annual_rate,
        )

        assert len(rows) > 0, "Report should have at least one row"

        for row in rows:
            if row.closing_balance > Decimal("0"):
                # Parse month_end from the row's month_year
                year, month = map(int, row.month_year.split("-"))
                month_end = _last_day_of_month(date(year, month, 1))

                expected_fv = _expected_future_value(
                    row.closing_balance, annual_rate, month_end, common_maturity_date
                )

                assert row.projected_future_value == expected_fv, (
                    f"Row {row.month_year}: projected_future_value={row.projected_future_value} "
                    f"!= expected={expected_fv} "
                    f"(CB={row.closing_balance}, rate={annual_rate}, "
                    f"month_end={month_end}, maturity={common_maturity_date})"
                )
            else:
                # When closing_balance <= 0, projected_future_value should be 0
                assert row.projected_future_value == Decimal("0.00"), (
                    f"Row {row.month_year}: projected_future_value should be 0.00 "
                    f"when closing_balance={row.closing_balance}, "
                    f"got {row.projected_future_value}"
                )
