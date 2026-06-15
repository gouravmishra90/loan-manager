# Feature: loan-creation-field-override-bug, Bug Condition Exploration
"""
Bug condition exploration property test for loan creation end_date override.

This test DEMONSTRATES the bug: when a user picks start_date and end_date that
do not align to exact month boundaries, the frontend computes loan_term_months
via integer month arithmetic and sends only start_date + loan_term_months. The
backend re-derives maturity_date = start_date + relativedelta(months=loan_term_months),
which differs from the user's intended end_date.

The property: for any valid (start_date, end_date) pair where end_date > start_date
and dates do NOT align to exact month boundaries, computing loan_term_months the
same way the frontend does and then creating a loan should produce a loan whose
maturity_date == end_date. This test is EXPECTED TO FAIL on unfixed code.

**Validates: Requirements 2.3, 2.4**
"""

import uuid
from datetime import date, timedelta

import pytest
from hypothesis import given, settings, HealthCheck, assume
from hypothesis.strategies import composite, dates, integers

from test.conftest import auth_headers


# ── Strategies ──────────────────────────────────────────────────────────────────


@composite
def non_month_aligned_date_pairs(draw):
    """
    Generate (start_date, end_date) pairs where:
    - end_date > start_date
    - The dates do NOT align to exact month boundaries, meaning
      start_date + relativedelta(months=N) != end_date for the computed N.

    Strategy: pick a start_date, then pick an end_date that has a different
    day-of-month from start_date (ensuring month arithmetic won't round-trip).
    """
    # Pick a start_date in a reasonable range
    start = draw(dates(min_value=date(2020, 1, 1), max_value=date(2028, 12, 1)))

    # Pick a number of months to offset (at least 1)
    month_offset = draw(integers(min_value=1, max_value=60))

    # Pick a day offset that makes end_date NOT align to month boundary
    # If start is on day 15, end on day 20 means relativedelta won't reproduce it
    day_offset = draw(integers(min_value=1, max_value=27))

    # Compute a candidate end_date: go forward by month_offset months, then
    # shift the day so it doesn't align
    end_year = start.year + (start.month - 1 + month_offset) // 12
    end_month = (start.month - 1 + month_offset) % 12 + 1

    # Use a day that differs from start.day to ensure non-alignment
    try:
        end = date(end_year, end_month, day_offset)
    except ValueError:
        # Invalid date (e.g., Feb 30), skip this example
        assume(False)
        return start, start  # unreachable

    # Ensure end_date > start_date
    assume(end > start)

    # Ensure the dates do NOT align to exact month boundaries:
    # i.e., the day of end_date != day of start_date
    # (when days match, relativedelta(months=N) would reproduce the end_date exactly)
    assume(end.day != start.day)

    return (start, end)


# ── Property Test ───────────────────────────────────────────────────────────────


class TestLoanCreationEndDateBug:
    """Bug exploration test: maturity_date should equal user's end_date."""

    @given(date_pair=non_month_aligned_date_pairs())
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    def test_maturity_date_equals_user_end_date(self, date_pair, client, pm_token):
        """
        Bug Condition Exploration:
        **Validates: Requirements 2.3, 2.4**

        For any (start_date, end_date) where end_date > start_date and dates
        do NOT align to month boundaries:
        1. Compute loan_term_months using frontend's integer month arithmetic
        2. Call create_loan API with start_date + loan_term_months
        3. Assert the returned maturity_date == end_date

        This SHOULD pass but WILL FAIL on unfixed code because the backend
        recomputes maturity_date = start_date + relativedelta(months=loan_term_months)
        which differs from end_date when days don't align.
        """
        headers = auth_headers(pm_token)
        start_date, end_date = date_pair

        # Compute loan_term_months the same way the frontend does:
        # (end_year - start_year) * 12 + (end_month - start_month)
        loan_term_months = (end_date.year - start_date.year) * 12 + (
            end_date.month - start_date.month
        )

        # loan_term_months must be positive
        assume(loan_term_months > 0)

        # Create a loan via the API
        unique_name = f"BugExplore Borrower {uuid.uuid4().hex[:8]}"
        payload = {
            "borrower_name": unique_name,
            "principal": 10000.00,
            "interest_rate": 5.0,
            "interest_rate_frequency": "ANNUAL",
            "loan_term_months": loan_term_months,
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
        }

        resp = client.post("/api/v1/loans/", json=payload, headers=headers)
        assert resp.status_code == 201, f"Loan creation failed: {resp.json()}"

        loan_data = resp.json()["data"]
        returned_maturity = loan_data["maturity_date"]

        # The bug: maturity_date is recomputed as start_date + relativedelta(months=N)
        # which will NOT equal end_date when days don't align.
        assert returned_maturity == end_date.isoformat(), (
            f"Bug confirmed: maturity_date={returned_maturity} != "
            f"end_date={end_date.isoformat()}. "
            f"start_date={start_date.isoformat()}, loan_term_months={loan_term_months}. "
            f"Backend recomputed maturity instead of preserving user's end_date."
        )


# ── Backward Compatibility Regression Test ──────────────────────────────────────


class TestBackwardCompatibility:
    """Regression test: maturity computed from loan_term_months when end_date is absent."""

    @given(
        start_date=dates(min_value=date(2020, 1, 1), max_value=date(2028, 12, 1)),
        loan_term_months=integers(min_value=1, max_value=60),
    )
    @settings(
        max_examples=10,
        suppress_health_check=[HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    def test_maturity_computed_from_loan_term_when_end_date_not_provided(
        self, start_date, loan_term_months, client, pm_token
    ):
        """
        Backward Compatibility Regression:
        **Validates: Requirements 3.4**

        When end_date is NOT provided in the request, the backend should still
        compute maturity_date from start_date + relativedelta(months=loan_term_months).

        This ensures backward compatibility for clients that don't send end_date.
        """
        from dateutil.relativedelta import relativedelta

        headers = auth_headers(pm_token)

        # Create a loan WITHOUT end_date
        unique_name = f"BackwardCompat Borrower {uuid.uuid4().hex[:8]}"
        payload = {
            "borrower_name": unique_name,
            "principal": 25000.00,
            "interest_rate": 4.5,
            "interest_rate_frequency": "ANNUAL",
            "loan_term_months": loan_term_months,
            "start_date": start_date.isoformat(),
            # end_date is intentionally NOT included
        }

        resp = client.post("/api/v1/loans/", json=payload, headers=headers)
        assert resp.status_code == 201, f"Loan creation failed: {resp.json()}"

        loan_data = resp.json()["data"]
        returned_maturity = loan_data["maturity_date"]

        # Expected: start_date + relativedelta(months=loan_term_months)
        expected_maturity = (start_date + relativedelta(months=loan_term_months)).isoformat()

        assert returned_maturity == expected_maturity, (
            f"Backward compatibility broken: maturity_date={returned_maturity} != "
            f"expected={expected_maturity}. "
            f"When end_date is not provided, backend should compute maturity from "
            f"start_date + relativedelta(months=loan_term_months)."
        )
