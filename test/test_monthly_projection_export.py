"""
Integration tests for monthly projection export endpoints.

Validates: Requirements 6.10, 6.11, 6.12, 6.13
"""

import pytest

from test.conftest import auth_headers


class TestMonthlyProjectionExportAuth:
    """Tests for role-based access control on export endpoints."""

    def test_xlsx_export_requires_auth(self, client):
        """GET export/xlsx without token returns 401."""
        response = client.get(
            "/api/v1/reports/borrower/1/monthly-projection/export/xlsx"
        )
        assert response.status_code == 401

    def test_pdf_export_requires_auth(self, client):
        """GET export/pdf without token returns 401."""
        response = client.get(
            "/api/v1/reports/borrower/1/monthly-projection/export/pdf"
        )
        assert response.status_code == 401

    def test_xlsx_export_requires_portfolio_manager_role(self, client, admin_token):
        """GET export/xlsx with ADMIN role returns 403 (requires PORTFOLIO_MANAGER)."""
        response = client.get(
            "/api/v1/reports/borrower/1/monthly-projection/export/xlsx",
            headers=auth_headers(admin_token),
        )
        assert response.status_code == 403

    def test_pdf_export_requires_portfolio_manager_role(self, client, admin_token):
        """GET export/pdf with ADMIN role returns 403 (requires PORTFOLIO_MANAGER)."""
        response = client.get(
            "/api/v1/reports/borrower/1/monthly-projection/export/pdf",
            headers=auth_headers(admin_token),
        )
        assert response.status_code == 403


class TestMonthlyProjectionExportValidation:
    """Tests for validation errors on export endpoints."""

    def test_xlsx_export_borrower_not_found(self, client, pm_token):
        """GET export/xlsx with non-existent borrower returns 404."""
        response = client.get(
            "/api/v1/reports/borrower/99999/monthly-projection/export/xlsx",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 404

    def test_pdf_export_borrower_not_found(self, client, pm_token):
        """GET export/pdf with non-existent borrower returns 404."""
        response = client.get(
            "/api/v1/reports/borrower/99999/monthly-projection/export/pdf",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 404


class TestMonthlyProjectionExportSuccess:
    """Tests for successful export generation."""

    @pytest.fixture(autouse=True)
    def setup_borrower_with_loan(self, client, pm_token):
        """Create a borrower with an active loan for export tests."""
        # Create a loan (also creates the borrower)
        loan_payload = {
            "borrower_name": "Export Test Borrower",
            "principal": 100000.00,
            "interest_rate": 8.0,
            "loan_term_months": 12,
            "start_date": "2024-01-01",
        }
        create_resp = client.post(
            "/api/v1/loans/",
            json=loan_payload,
            headers=auth_headers(pm_token),
        )
        assert create_resp.status_code == 201
        loan_data = create_resp.json()["data"]
        self.loan_id = loan_data["loan_id"]
        self.borrower_id = loan_data["borrower_id"]

    def test_xlsx_export_returns_correct_content_type(self, client, pm_token):
        """GET export/xlsx returns correct xlsx content type."""
        response = client.get(
            f"/api/v1/reports/borrower/{self.borrower_id}/monthly-projection/export/xlsx",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 200
        content_type = response.headers.get("content-type", "")
        assert "spreadsheetml" in content_type

    def test_xlsx_export_returns_attachment_disposition(self, client, pm_token):
        """GET export/xlsx returns Content-Disposition with attachment and .xlsx."""
        response = client.get(
            f"/api/v1/reports/borrower/{self.borrower_id}/monthly-projection/export/xlsx",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 200
        content_disp = response.headers.get("content-disposition", "")
        assert "attachment" in content_disp
        assert ".xlsx" in content_disp

    def test_xlsx_export_returns_valid_file(self, client, pm_token):
        """GET export/xlsx returns non-empty bytes that start with xlsx magic bytes."""
        response = client.get(
            f"/api/v1/reports/borrower/{self.borrower_id}/monthly-projection/export/xlsx",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 200
        # xlsx files are ZIP archives — they start with PK magic bytes
        assert response.content[:2] == b"PK"
        assert len(response.content) > 100  # Should have meaningful content

    def test_pdf_export_returns_correct_content_type(self, client, pm_token):
        """GET export/pdf returns correct application/pdf content type."""
        response = client.get(
            f"/api/v1/reports/borrower/{self.borrower_id}/monthly-projection/export/pdf",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 200
        content_type = response.headers.get("content-type", "")
        assert "application/pdf" in content_type

    def test_pdf_export_returns_attachment_disposition(self, client, pm_token):
        """GET export/pdf returns Content-Disposition with attachment and .pdf."""
        response = client.get(
            f"/api/v1/reports/borrower/{self.borrower_id}/monthly-projection/export/pdf",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 200
        content_disp = response.headers.get("content-disposition", "")
        assert "attachment" in content_disp
        assert ".pdf" in content_disp

    def test_pdf_export_returns_valid_file(self, client, pm_token):
        """GET export/pdf returns non-empty bytes that start with PDF magic bytes."""
        response = client.get(
            f"/api/v1/reports/borrower/{self.borrower_id}/monthly-projection/export/pdf",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 200
        # PDF files start with %PDF magic bytes
        assert response.content[:4] == b"%PDF"
        assert len(response.content) > 100  # Should have meaningful content
