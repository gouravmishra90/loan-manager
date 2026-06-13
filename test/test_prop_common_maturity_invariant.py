# Feature: loan-portfolio-enhancements, Property 5: Common Maturity Invariant
"""
Property-based test for the Common Maturity Invariant.

Property 5: Common Maturity Invariant
For any borrower with one or more active (non-deleted) loans, after any loan
creation operation, ALL active loans for that borrower SHALL have the same
maturity_date value, which equals the common_maturity_date stored on the
borrower record, which equals the maturity date of the most recently created loan.

**Validates: Requirements 4.2, 4.3, 4.4**
"""

import pytest
from datetime import date
from dateutil.relativedelta import relativedelta
from hypothesis import given, settings, assume
from hypothesis.strategies import (
    composite,
    integers,
    lists,
    dates as st_dates,
)
from sqlalchemy import text

from test.conftest import auth_headers


# ── Strategies ────────────────────────────────────────────────────────────────

# Generate reasonable start dates (not too far in past or future)
start_date_strategy = st_dates(
    min_value=date(2020, 1, 1),
    max_value=date(2030, 12, 31),
)

# Generate realistic loan terms (1 to 120 months = up to 10 years)
term_strategy = integers(min_value=1, max_value=120)

# Generate principals between 1000 and 1,000,000
principal_strategy = integers(min_value=1000, max_value=1000000)


@composite
def loan_params_list(draw):
    """
    Generate a list of 2-4 loan parameter sets for the same borrower.
    Each loan has a distinct start_date and term_months combination.
    """
    num_loans = draw(integers(min_value=2, max_value=4))
    loans = []
    for _ in range(num_loans):
        start = draw(start_date_strategy)
        term = draw(term_strategy)
        principal = draw(principal_strategy)
        loans.append({
            "start_date": start,
            "loan_term_months": term,
            "principal": float(principal),
        })
    return loans


# ── Test Class ────────────────────────────────────────────────────────────────


class TestCommonMaturityInvariant:
    """Property tests for Common Maturity Invariant — Property 5."""

    @given(loan_params=loan_params_list())
    @settings(max_examples=25, deadline=None)
    def test_all_active_loans_share_maturity_after_creation(
        self, loan_params, client, pm_token
    ):
        """
        Property 5: Common Maturity Invariant
        **Validates: Requirements 4.2, 4.3, 4.4**

        After creating multiple loans for the same borrower, ALL active loans
        must share the same maturity_date, which equals the borrower's
        common_maturity_date, which equals the maturity derived from the
        most recently created loan.
        """
        from backend.data_access.db import SessionLocal

        # Create loans sequentially for a unique borrower
        borrower_name = f"PropTest Maturity {id(loan_params)}"
        borrower_id = None

        for i, params in enumerate(loan_params):
            payload = {
                "borrower_name": borrower_name,
                "principal": params["principal"],
                "interest_rate": 5.0,
                "loan_term_months": params["loan_term_months"],
                "start_date": params["start_date"].isoformat(),
                "borrower_email": f"maturity_test_{id(loan_params)}@test.com",
                "borrower_phone": "+1-555-0100",
            }

            # For second+ loans, use the borrower_id from the first loan
            if borrower_id is not None:
                payload["borrower_id"] = borrower_id

            resp = client.post(
                "/api/v1/loans/",
                json=payload,
                headers=auth_headers(pm_token),
            )
            assert resp.status_code == 201, (
                f"Loan creation {i+1} failed: {resp.text}"
            )
            data = resp.json()["data"]

            if borrower_id is None:
                borrower_id = data["borrower_id"]

        # The last loan created determines the expected common maturity
        last_params = loan_params[-1]
        expected_maturity = (
            last_params["start_date"]
            + relativedelta(months=last_params["loan_term_months"])
        )

        # Verify: Query database directly to check all active loans
        session = SessionLocal()
        try:
            # Get all active loans for this borrower
            rows = session.execute(
                text("""
                    SELECT loan_id, maturity_date
                    FROM loans
                    WHERE borrower_id = :borrower_id AND is_deleted = FALSE
                """),
                {"borrower_id": borrower_id},
            ).fetchall()

            assert len(rows) == len(loan_params), (
                f"Expected {len(loan_params)} active loans, got {len(rows)}"
            )

            # Assert ALL active loans have the same maturity_date
            maturity_dates = set()
            for row in rows:
                mat_date = row.maturity_date
                if isinstance(mat_date, str):
                    mat_date = date.fromisoformat(mat_date)
                maturity_dates.add(mat_date)

            assert len(maturity_dates) == 1, (
                f"Expected all loans to share one maturity_date, "
                f"but found {len(maturity_dates)} distinct dates: {maturity_dates}"
            )

            shared_maturity = maturity_dates.pop()

            # Assert the shared maturity matches the last loan's derived maturity
            assert shared_maturity == expected_maturity, (
                f"Shared maturity_date {shared_maturity} does not match "
                f"expected {expected_maturity} (derived from last loan: "
                f"start={last_params['start_date']}, "
                f"term={last_params['loan_term_months']})"
            )

            # Get borrower's common_maturity_date
            borrower_row = session.execute(
                text("""
                    SELECT common_maturity_date
                    FROM borrowers
                    WHERE borrower_id = :borrower_id
                """),
                {"borrower_id": borrower_id},
            ).fetchone()

            assert borrower_row is not None, (
                f"Borrower {borrower_id} not found"
            )

            common_maturity = borrower_row.common_maturity_date
            if isinstance(common_maturity, str):
                common_maturity = date.fromisoformat(common_maturity)

            # Assert borrower's common_maturity_date matches the shared maturity
            assert common_maturity == expected_maturity, (
                f"Borrower common_maturity_date {common_maturity} does not "
                f"match expected {expected_maturity}"
            )

        finally:
            session.close()
