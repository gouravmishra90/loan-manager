# Feature: loan-portfolio-enhancements, Property 6: Common Maturity Recalculation After Deletion
"""
Property-based test for common maturity recalculation after loan deletion.

Property 6: Common Maturity Recalculation After Deletion
For any borrower with N active loans (N >= 2), when the loan defining the
common maturity is deleted, the new common_maturity_date SHALL come from
the most recently created remaining active loan.

**Validates: Requirements 4.5**
"""

import time
import uuid

import pytest
from datetime import date
from dateutil.relativedelta import relativedelta
from hypothesis import given, settings, HealthCheck
from hypothesis.strategies import (
    composite,
    dates as st_dates,
    integers,
    lists,
)
from sqlalchemy import text

from test.conftest import auth_headers


# ── Strategies ──────────────────────────────────────────────────────────────────

# Loan term in months: 1 to 60 (up to 5 years)
loan_term_strategy = integers(min_value=1, max_value=60)

# Start date strategy: valid dates that won't overflow with relativedelta
start_date_strategy = st_dates(
    min_value=date(2020, 1, 1),
    max_value=date(2028, 12, 31),
)


@composite
def loan_params(draw):
    """Generate parameters for a single loan (start_date and loan_term_months)."""
    start = draw(start_date_strategy)
    term = draw(loan_term_strategy)
    return {"start_date": start.isoformat(), "loan_term_months": term}


@composite
def loan_sequence(draw):
    """Generate a sequence of 2-4 loan parameter sets with varying terms."""
    n = draw(integers(min_value=2, max_value=4))
    loans = draw(lists(loan_params(), min_size=n, max_size=n))
    return loans


# ── Property Test ───────────────────────────────────────────────────────────────


class TestCommonMaturityRecalculationAfterDeletion:
    """Property tests for common maturity recalculation after deletion — Property 6."""

    @given(loan_list=loan_sequence())
    @settings(
        max_examples=15,
        suppress_health_check=[HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    def test_common_maturity_recalculated_from_most_recent_remaining_loan(
        self, loan_list, client, pm_token, admin_token
    ):
        """
        Property 6: Common Maturity Recalculation After Deletion
        **Validates: Requirements 4.5**

        For N >= 2 loans created sequentially for a borrower:
        1. The last loan's maturity becomes the common maturity for all loans
        2. After deleting the last loan, the system recalculates common maturity
           from the most recently created remaining active loan
        3. The borrower's common_maturity_date must equal the maturity_date stored
           on the most recently created remaining loan
        4. All remaining loans must share the same maturity_date
        """
        from backend.data_access.db import SessionLocal

        pm_headers = auth_headers(pm_token)
        admin_headers = auth_headers(admin_token)

        # Create a unique borrower for this test run
        unique_name = f"PropTest MatDel {uuid.uuid4().hex[:8]}"

        # Create loans sequentially — track IDs
        borrower_id = None
        loan_ids = []

        for i, params in enumerate(loan_list):
            payload = {
                "borrower_name": unique_name,
                "principal": 1000.00 + i * 500,
                "interest_rate": 5.0,
                "interest_rate_frequency": "ANNUAL",
                "loan_term_months": params["loan_term_months"],
                "start_date": params["start_date"],
            }
            if borrower_id is not None:
                payload["borrower_id"] = borrower_id

            resp = client.post("/api/v1/loans/", json=payload, headers=pm_headers)
            assert resp.status_code == 201, (
                f"Loan creation failed: {resp.json()}"
            )
            data = resp.json()["data"]

            if borrower_id is None:
                borrower_id = data["borrower_id"]

            loan_ids.append(data["loan_id"])

            # Delay to ensure distinct created_at timestamps (SQLite second precision)
            if i < len(loan_list) - 1:
                time.sleep(1.05)

        # Delete the last loan (the one that defined the current common maturity)
        last_loan_id = loan_ids[-1]
        del_resp = client.delete(
            f"/api/v1/loans/{last_loan_id}",
            headers=admin_headers,
        )
        assert del_resp.status_code == 200, (
            f"Loan deletion failed: {del_resp.json()}"
        )

        # After deletion, verify the recalculation results via direct DB access
        session = SessionLocal()
        try:
            # Find the most recently created remaining active loan
            most_recent_remaining = session.execute(
                text("""
                    SELECT loan_id, maturity_date, created_at
                    FROM loans
                    WHERE borrower_id = :borrower_id AND is_deleted = FALSE
                    ORDER BY created_at DESC
                    LIMIT 1
                """),
                {"borrower_id": borrower_id},
            ).fetchone()

            assert most_recent_remaining is not None, (
                "Expected at least one remaining active loan after deletion"
            )

            # The expected common maturity is the maturity_date of the most
            # recently created remaining loan
            expected_maturity = most_recent_remaining.maturity_date
            if isinstance(expected_maturity, str):
                expected_maturity = date.fromisoformat(expected_maturity)

            # Verify the borrower's common_maturity_date matches
            borrower_row = session.execute(
                text("""
                    SELECT common_maturity_date
                    FROM borrowers
                    WHERE borrower_id = :borrower_id
                """),
                {"borrower_id": borrower_id},
            ).fetchone()

            assert borrower_row is not None, f"Borrower {borrower_id} not found"
            common_maturity = borrower_row.common_maturity_date
            if isinstance(common_maturity, str):
                common_maturity = date.fromisoformat(common_maturity)

            assert common_maturity == expected_maturity, (
                f"Borrower common_maturity_date {common_maturity} does not match "
                f"maturity_date {expected_maturity} of most recently created "
                f"remaining loan (loan_id={most_recent_remaining.loan_id})"
            )

            # Verify ALL remaining active loans share the same maturity_date
            all_remaining = session.execute(
                text("""
                    SELECT loan_id, maturity_date
                    FROM loans
                    WHERE borrower_id = :borrower_id AND is_deleted = FALSE
                """),
                {"borrower_id": borrower_id},
            ).fetchall()

            assert len(all_remaining) == len(loan_list) - 1, (
                f"Expected {len(loan_list) - 1} remaining loans, "
                f"got {len(all_remaining)}"
            )

            for row in all_remaining:
                mat = row.maturity_date
                if isinstance(mat, str):
                    mat = date.fromisoformat(mat)
                assert mat == expected_maturity, (
                    f"Loan {row.loan_id} has maturity_date {mat}, "
                    f"expected {expected_maturity} (common maturity after deletion)"
                )

            # Verify the deleted loan is actually marked as deleted
            deleted_loan = session.execute(
                text("""
                    SELECT is_deleted
                    FROM loans
                    WHERE loan_id = :loan_id
                """),
                {"loan_id": last_loan_id},
            ).fetchone()

            assert deleted_loan is not None
            assert deleted_loan.is_deleted == 1 or deleted_loan.is_deleted is True, (
                f"Loan {last_loan_id} should be soft-deleted"
            )

        finally:
            session.close()
