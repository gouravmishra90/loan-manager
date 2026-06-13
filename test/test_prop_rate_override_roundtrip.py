# Feature: loan-portfolio-enhancements, Property 2: Rate Override Round-Trip
"""
Property-based test for rate override round-trip.

Property 2: Rate Override Round-Trip
For any valid interest rate R (0.01–100.00, up to 2dp) and frequency
F ∈ {MONTHLY, ANNUAL}, creating a loan with those values and retrieving it
SHALL yield a persisted record with interest_rate == R and
interest_rate_frequency == F.

**Validates: Requirements 1.3**
"""

import uuid

import pytest
from hypothesis import given, settings, HealthCheck
from hypothesis.strategies import (
    floats,
    sampled_from,
)

from test.conftest import auth_headers


# ── Strategies ──────────────────────────────────────────────────────────────────

# Interest rate: 0.01 to 100.00, rounded to 2 decimal places
rate_strategy = floats(
    min_value=0.01,
    max_value=100.0,
    allow_nan=False,
    allow_infinity=False,
).map(lambda x: round(x, 2))

# Frequency: either MONTHLY or ANNUAL
frequency_strategy = sampled_from(["MONTHLY", "ANNUAL"])


# ── Property Test ───────────────────────────────────────────────────────────────


class TestRateOverrideRoundTrip:
    """Property tests for rate override round-trip — Property 2."""

    @given(rate=rate_strategy, frequency=frequency_strategy)
    @settings(
        max_examples=30,
        suppress_health_check=[HealthCheck.function_scoped_fixture],
        deadline=None,
    )
    def test_rate_and_frequency_persisted_correctly(
        self, rate, frequency, client, pm_token
    ):
        """
        Property 2: Rate Override Round-Trip
        **Validates: Requirements 1.3**

        Generate valid rate R (0.01–100.00, 2dp) and frequency F.
        Create loan with those values, retrieve it, assert persisted
        record has interest_rate == R and interest_rate_frequency == F.
        """
        pm_headers = auth_headers(pm_token)

        # Create a unique borrower for each test case
        unique_name = f"RateRoundTrip Borrower {uuid.uuid4().hex[:8]}"

        payload = {
            "borrower_name": unique_name,
            "principal": 10000.0,
            "interest_rate": rate,
            "interest_rate_frequency": frequency,
            "loan_term_months": 12,
            "start_date": "2025-01-01",
        }

        # Create the loan
        create_resp = client.post(
            "/api/v1/loans/", json=payload, headers=pm_headers
        )
        assert create_resp.status_code == 201, (
            f"Loan creation failed: {create_resp.json()}"
        )

        loan_data = create_resp.json()["data"]
        loan_id = loan_data["loan_id"]

        # Retrieve the loan independently to confirm persistence
        get_resp = client.get(
            f"/api/v1/loans/{loan_id}", headers=pm_headers
        )
        assert get_resp.status_code == 200, (
            f"Loan retrieval failed: {get_resp.json()}"
        )

        persisted = get_resp.json()["data"]

        # Assert rate round-trip
        assert float(persisted["interest_rate"]) == pytest.approx(rate, abs=0.001), (
            f"Expected interest_rate={rate}, "
            f"got {persisted['interest_rate']}. "
            f"Frequency={frequency}"
        )

        # Assert frequency round-trip
        assert persisted["interest_rate_frequency"] == frequency, (
            f"Expected interest_rate_frequency='{frequency}', "
            f"got '{persisted['interest_rate_frequency']}'. "
            f"Rate={rate}"
        )
