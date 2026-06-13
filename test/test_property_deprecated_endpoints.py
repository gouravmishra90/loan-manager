# Feature: portfolio-centric-lending, Property 11: Deprecated endpoints return 410 Gone
"""
Property-based tests for deprecated endpoint behavior.

Property 11: Deprecated endpoints return 410 Gone
For any request to a deprecated loan-level calculation endpoint
(e.g., GET /api/v1/loans/{id}/amortization), the system SHALL respond
with HTTP status 410 and a body containing a message directing to the
portfolio-level equivalent.

**Validates: Requirements 10.5**
"""

import os

# Set environment variables before any backend imports
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["RATE_LIMIT_PER_MIN"] = "10000"

from hypothesis import given, settings
from hypothesis.strategies import integers
from fastapi.testclient import TestClient

from backend.app import app

client = TestClient(app)


# ── Strategy ───────────────────────────────────────────────────────────────────

# Random loan IDs from 1 to 100000
loan_id_strategy = integers(min_value=1, max_value=100000)


# ── Property Test ──────────────────────────────────────────────────────────────

class TestDeprecatedEndpointsReturn410:
    """Property 11: Deprecated endpoints return 410 Gone."""

    @given(loan_id=loan_id_strategy)
    @settings(max_examples=50)
    def test_deprecated_amortization_endpoint_returns_410(self, loan_id: int):
        """
        Property 11: Deprecated endpoints return 410 Gone
        **Validates: Requirements 10.5**

        For any valid loan_id, GET /api/v1/loans/{loan_id}/amortization
        returns HTTP 410 with code DEPRECATED_ENDPOINT and a redirect message
        pointing to the portfolio-level amortization endpoint.
        """
        response = client.get(f"/api/v1/loans/{loan_id}/amortization")

        # Status code must be 410 Gone
        assert response.status_code == 410, (
            f"Expected status 410 for loan_id={loan_id}, got {response.status_code}"
        )

        body = response.json()

        # Response must contain the DEPRECATED_ENDPOINT code
        assert body.get("code") == "DEPRECATED_ENDPOINT", (
            f"Expected code='DEPRECATED_ENDPOINT' for loan_id={loan_id}, "
            f"got code='{body.get('code')}'"
        )

        # Response must contain a message directing to the portfolio-level endpoint
        message = body.get("message", "")
        assert "/api/v1/borrowers/" in message and "/amortization" in message, (
            f"Expected message to contain redirect to "
            f"/api/v1/borrowers/{{portfolio_id}}/amortization for loan_id={loan_id}, "
            f"got message='{message}'"
        )
