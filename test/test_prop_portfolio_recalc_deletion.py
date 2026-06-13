# Feature: loan-portfolio-enhancements, Property 3: Portfolio Recalculation After Deletion
"""
Property-based test for portfolio recalculation after deletion.

Property 3: Portfolio Recalculation After Deletion
For any borrower with N active loans (N >= 2), when one loan with principal P
is soft-deleted, the borrower's recalculated total_principal SHALL equal the
sum of principals of the remaining (N-1) non-deleted loans, and
active_loan_count SHALL equal N-1.

**Validates: Requirements 3.3**
"""

import uuid

import pytest
from hypothesis import given, settings, HealthCheck
from hypothesis.strategies import (
    composite,
    floats,
    integers,
)

from test.conftest import auth_headers


# ── Strategies ──────────────────────────────────────────────────────────────────

# Principal amounts: $1,000 to $100,000 rounded to 2dp
principal_strategy = floats(
    min_value=1000.0,
    max_value=100000.0,
    allow_nan=False,
    allow_infinity=False,
).map(lambda x: round(x, 2))


@composite
def deletion_scenario(draw):
    """
    Generate a scenario: N loans (2-4) with distinct principals,
    and an index indicating which loan to delete.
    """
    n = draw(integers(min_value=2, max_value=4))
    principals = [draw(principal_strategy) for _ in range(n)]
    delete_index = draw(integers(min_value=0, max_value=n - 1))
    return {"principals": principals, "delete_index": delete_index}


# ── Property Test ───────────────────────────────────────────────────────────────


class TestPortfolioRecalcAfterDeletion:
    """Property tests for portfolio recalculation after deletion — Property 3."""

    @given(scenario=deletion_scenario())
    @settings(
        max_examples=20,
        suppress_health_check=[HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    def test_total_principal_and_count_after_deletion(
        self, scenario, client, pm_token, admin_token
    ):
        """
        Property 3: Portfolio Recalculation After Deletion
        **Validates: Requirements 3.3**

        Generate N >= 2 loans, delete one with principal P.
        Assert total_principal == sum of remaining loans' principals,
        active_loan_count == N-1.
        """
        principals = scenario["principals"]
        delete_index = scenario["delete_index"]
        n = len(principals)

        pm_headers = auth_headers(pm_token)
        admin_headers = auth_headers(admin_token)

        # Create a unique borrower for this test run
        unique_name = f"RecalcProp Borrower {uuid.uuid4().hex[:8]}"

        # Create N loans for the same borrower
        borrower_id = None
        loan_ids = []

        for i, principal in enumerate(principals):
            payload = {
                "borrower_name": unique_name,
                "principal": principal,
                "interest_rate": 5.0,
                "interest_rate_frequency": "ANNUAL",
                "loan_term_months": 12,
                "start_date": "2025-01-01",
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

        # Delete one loan (admin only)
        loan_to_delete = loan_ids[delete_index]
        del_resp = client.delete(
            f"/api/v1/loans/{loan_to_delete}",
            headers=admin_headers,
        )
        assert del_resp.status_code == 200, (
            f"Loan deletion failed: {del_resp.json()}"
        )

        metrics = del_resp.json()["data"]

        # Expected values: sum of remaining principals, count = N-1
        remaining_principals = [
            p for i, p in enumerate(principals) if i != delete_index
        ]
        expected_total = round(sum(remaining_principals), 2)
        expected_count = n - 1

        assert metrics["active_loan_count"] == expected_count, (
            f"Expected active_loan_count={expected_count}, "
            f"got {metrics['active_loan_count']}. "
            f"N={n}, deleted index={delete_index}"
        )

        assert pytest.approx(metrics["total_principal"], abs=0.01) == expected_total, (
            f"Expected total_principal={expected_total}, "
            f"got {metrics['total_principal']}. "
            f"Principals={principals}, deleted index={delete_index}"
        )
