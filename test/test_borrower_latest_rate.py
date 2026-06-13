"""
Tests for GET /api/v1/borrowers/{id}/latest-rate endpoint.

Validates: Requirements 1.1, 1.4, 1.5
"""

import pytest

from test.conftest import auth_headers


class TestGetLatestRate:
    """Tests for the latest-rate endpoint."""

    def test_returns_latest_rate_from_most_recent_loan(self, client, pm_token):
        """Requirement 1.1: Returns rate from the most recently created non-deleted loan."""
        import time
        headers = auth_headers(pm_token)

        # Create a loan with a specific rate
        resp1 = client.post(
            "/api/v1/loans/",
            json={
                "borrower_name": "Rate Test Borrower",
                "borrower_email": "rate@test.com",
                "principal": 1000.00,
                "interest_rate": 5.0,
                "interest_rate_frequency": "ANNUAL",
                "loan_term_months": 12,
                "start_date": "2025-01-01",
            },
            headers=headers,
        )
        assert resp1.status_code == 201
        borrower_id = resp1.json()["data"]["borrower_id"]

        # Small delay to ensure distinct created_at timestamps
        time.sleep(1.1)

        # Create a second loan with a different rate for the same borrower
        resp2 = client.post(
            "/api/v1/loans/",
            json={
                "borrower_id": borrower_id,
                "borrower_name": "Rate Test Borrower",
                "principal": 2000.00,
                "interest_rate": 7.5,
                "interest_rate_frequency": "MONTHLY",
                "loan_term_months": 24,
                "start_date": "2025-02-01",
            },
            headers=headers,
        )
        assert resp2.status_code == 201
        # Verify the second loan is for the same borrower
        assert resp2.json()["data"]["borrower_id"] == borrower_id

        # Fetch latest rate — should be from the second loan
        rate_resp = client.get(
            f"/api/v1/borrowers/{borrower_id}/latest-rate",
            headers=headers,
        )
        assert rate_resp.status_code == 200
        data = rate_resp.json()["data"]
        assert data["interest_rate"] == 7.5
        assert data["interest_rate_frequency"] == "MONTHLY"

    def test_returns_empty_object_when_no_loans(self, client, pm_token):
        """Requirement 1.4: Returns empty data when no prior loans exist."""
        headers = auth_headers(pm_token)

        # Create a borrower with no loans
        borrower_resp = client.post(
            "/api/v1/borrowers/",
            json={"borrower_name": "No Loans Borrower"},
            headers=headers,
        )
        assert borrower_resp.status_code == 201
        borrower_id = borrower_resp.json()["data"]["borrower_id"]

        # Fetch latest rate — should be empty
        rate_resp = client.get(
            f"/api/v1/borrowers/{borrower_id}/latest-rate",
            headers=headers,
        )
        assert rate_resp.status_code == 200
        data = rate_resp.json()["data"]
        assert data == {}

    def test_returns_404_for_nonexistent_borrower(self, client, pm_token):
        """Returns 404 when borrower ID doesn't exist."""
        headers = auth_headers(pm_token)

        rate_resp = client.get(
            "/api/v1/borrowers/999999/latest-rate",
            headers=headers,
        )
        assert rate_resp.status_code == 404

    def test_requires_authentication(self, client):
        """Returns 401 when no auth token is provided."""
        rate_resp = client.get("/api/v1/borrowers/1/latest-rate")
        assert rate_resp.status_code == 401
