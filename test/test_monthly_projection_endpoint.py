"""
Integration tests for GET /api/v1/reports/borrower/{id}/monthly-projection endpoint.

Validates: Requirements 6.1, 6.2, 6.13, 6.14
"""

import pytest

from test.conftest import auth_headers


class TestMonthlyProjectionAuth:
    """Tests for role-based access control on the monthly projection endpoint."""

    def test_returns_403_for_non_portfolio_manager(self, client, admin_token):
        """Non-PORTFOLIO_MANAGER role (ADMIN) gets 403."""
        response = client.get(
            "/api/v1/reports/borrower/1/monthly-projection",
            headers=auth_headers(admin_token),
        )
        assert response.status_code == 403

    def test_returns_401_without_auth(self, client):
        """No token returns 401."""
        response = client.get("/api/v1/reports/borrower/1/monthly-projection")
        assert response.status_code == 401


class TestMonthlyProjectionValidation:
    """Tests for input validation on the monthly projection endpoint."""

    def test_returns_404_for_nonexistent_borrower(self, client, pm_token):
        """Non-existent borrower ID returns 404."""
        response = client.get(
            "/api/v1/reports/borrower/99999/monthly-projection",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 404
        detail = response.json()["detail"]
        assert detail["success"] is False
        assert detail["error"]["code"] == "NOT_FOUND"

    def test_returns_400_for_borrower_with_no_loans(self, client, pm_token):
        """Borrower with no active loans returns 400."""
        # Create a borrower with no loans
        borrower_resp = client.post(
            "/api/v1/borrowers/",
            json={"borrower_name": "No Loans Borrower", "email": "noloan@test.com"},
            headers=auth_headers(pm_token),
        )
        assert borrower_resp.status_code == 201
        borrower_id = borrower_resp.json()["data"]["borrower_id"]

        response = client.get(
            f"/api/v1/reports/borrower/{borrower_id}/monthly-projection",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 400
        detail = response.json()["detail"]
        assert detail["success"] is False
        assert detail["error"]["code"] == "VALIDATION_ERROR"
        assert "no active loans" in detail["error"]["message"].lower()


class TestMonthlyProjectionSuccess:
    """Tests for successful monthly projection generation."""

    def test_returns_projection_for_borrower_with_loan(self, client, pm_token):
        """Borrower with active loan returns valid monthly projection."""
        # Create a loan (which auto-creates borrower)
        loan_payload = {
            "borrower_name": "Projection Test Borrower",
            "principal": 100000.00,
            "interest_rate": 8.0,
            "interest_rate_frequency": "ANNUAL",
            "loan_term_months": 12,
            "start_date": "2024-06-01",
        }
        create_resp = client.post(
            "/api/v1/loans/",
            json=loan_payload,
            headers=auth_headers(pm_token),
        )
        assert create_resp.status_code == 201
        loan_data = create_resp.json()["data"]
        borrower_id = loan_data["borrower_id"]

        # Generate monthly projection
        response = client.get(
            f"/api/v1/reports/borrower/{borrower_id}/monthly-projection",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert isinstance(data["data"], list)
        assert len(data["data"]) > 0

        # Verify row structure (Requirement 6.3)
        first_row = data["data"][0]
        required_fields = [
            "month_year",
            "opening_balance",
            "principal_added",
            "principal_removed",
            "interest_accrued",
            "interest_capitalized",
            "closing_balance",
            "projected_future_value",
            "portfolio_maturity_date",
        ]
        for field in required_fields:
            assert field in first_row, f"Missing field: {field}"

        # First row opening balance should be 0 (Requirement 6.4)
        assert first_row["opening_balance"] == "0.00"

        # Verify month_year format (YYYY-MM)
        assert len(first_row["month_year"]) == 7
        assert first_row["month_year"][4] == "-"
