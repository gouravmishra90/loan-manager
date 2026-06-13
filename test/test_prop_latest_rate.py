# Feature: loan-portfolio-enhancements, Property 1: Latest Rate Retrieval
"""
Property-based test for latest rate retrieval.

Property 1: Latest Rate Retrieval
For any borrower with N non-deleted loans (N >= 1), each having a distinct
created_at timestamp, get_latest_rate_for_borrower SHALL return the
interest_rate and interest_rate_frequency from the loan with the maximum
created_at value.

**Validates: Requirements 1.1**
"""

import time
import uuid

import pytest
from decimal import Decimal
from hypothesis import given, settings, HealthCheck
from hypothesis.strategies import (
    composite,
    decimals,
    sampled_from,
    tuples,
)

from test.conftest import auth_headers


# ── Strategies ──────────────────────────────────────────────────────────────────

# Interest rate: 1.00 to 30.00 with 2 decimal places
interest_rate_strategy = decimals(
    min_value="1.00",
    max_value="30.00",
    places=2,
    allow_nan=False,
    allow_infinity=False,
)

# Frequency: MONTHLY or ANNUAL
frequency_strategy = sampled_from(["MONTHLY", "ANNUAL"])


@composite
def two_distinct_loan_params(draw):
    """Generate parameters for two loans with potentially different rates/frequencies.

    Returns (first_loan, second_loan) where second_loan is the one that
    should be returned by the latest-rate endpoint.
    """
    rate1 = draw(interest_rate_strategy)
    freq1 = draw(frequency_strategy)
    rate2 = draw(interest_rate_strategy)
    freq2 = draw(frequency_strategy)
    return (
        {"interest_rate": float(rate1), "interest_rate_frequency": freq1},
        {"interest_rate": float(rate2), "interest_rate_frequency": freq2},
    )


# ── Property Test ───────────────────────────────────────────────────────────────


class TestLatestRateRetrieval:
    """Property tests for latest rate retrieval — Property 1."""

    @given(loan_pair=two_distinct_loan_params())
    @settings(
        max_examples=25,
        suppress_health_check=[HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    def test_latest_rate_matches_most_recently_created_loan(
        self, loan_pair, client, pm_token
    ):
        """
        Property 1: Latest Rate Retrieval
        **Validates: Requirements 1.1**

        For any 2 loans created sequentially for a borrower (with distinct
        created_at timestamps), GET /api/v1/borrowers/{id}/latest-rate SHALL
        return the interest_rate and interest_rate_frequency from the
        last-created loan.
        """
        headers = auth_headers(pm_token)
        first_loan, second_loan = loan_pair

        # Create a unique borrower for this test run
        unique_name = f"PropTest Borrower {uuid.uuid4().hex[:8]}"

        # Create first loan
        payload1 = {
            "borrower_name": unique_name,
            "principal": 1000.00,
            "interest_rate": first_loan["interest_rate"],
            "interest_rate_frequency": first_loan["interest_rate_frequency"],
            "loan_term_months": 12,
            "start_date": "2025-01-01",
        }
        resp1 = client.post("/api/v1/loans/", json=payload1, headers=headers)
        assert resp1.status_code == 201, f"First loan creation failed: {resp1.json()}"
        borrower_id = resp1.json()["data"]["borrower_id"]

        # Delay to ensure distinct created_at timestamp (SQLite second precision)
        time.sleep(1.1)

        # Create second loan for the same borrower
        payload2 = {
            "borrower_id": borrower_id,
            "borrower_name": unique_name,
            "principal": 2000.00,
            "interest_rate": second_loan["interest_rate"],
            "interest_rate_frequency": second_loan["interest_rate_frequency"],
            "loan_term_months": 24,
            "start_date": "2025-02-01",
        }
        resp2 = client.post("/api/v1/loans/", json=payload2, headers=headers)
        assert resp2.status_code == 201, f"Second loan creation failed: {resp2.json()}"

        # The second (most recently created) loan's rate should be the "latest rate"
        expected_rate = second_loan["interest_rate"]
        expected_freq = second_loan["interest_rate_frequency"]

        # Fetch latest rate
        rate_resp = client.get(
            f"/api/v1/borrowers/{borrower_id}/latest-rate",
            headers=headers,
        )
        assert rate_resp.status_code == 200
        data = rate_resp.json()["data"]

        assert float(data["interest_rate"]) == pytest.approx(
            expected_rate, abs=0.01
        ), (
            f"Expected interest_rate={expected_rate} from last loan, "
            f"got {data['interest_rate']}"
        )
        assert data["interest_rate_frequency"] == expected_freq, (
            f"Expected frequency={expected_freq} from last loan, "
            f"got {data['interest_rate_frequency']}"
        )
