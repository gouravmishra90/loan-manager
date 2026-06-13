"""
Integration tests for report endpoints.

Validates: Requirements 8.2, 8.5, 8.7
"""

import csv
import io

import pytest

from test.conftest import auth_headers


class TestPortfolioStats:
    """Tests for GET /api/v1/reports/portfolio."""

    def test_portfolio_stats_structure(self, client, pm_token):
        """GET /portfolio returns correct response structure with numeric fields."""
        response = client.get(
            "/api/v1/reports/portfolio",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        stats = data["data"]
        # Verify all expected keys exist and are numeric
        assert isinstance(stats["total_portfolio_value"], (int, float))
        assert isinstance(stats["average_interest_rate"], (int, float))
        assert isinstance(stats["active_loan_count"], (int, float))
        assert isinstance(stats["delinquent_loan_count"], (int, float))
        assert isinstance(stats["total_payments_this_period"], (int, float))
        assert isinstance(stats["total_loan_count"], (int, float))
        # Values should be non-negative
        assert stats["total_portfolio_value"] >= 0
        assert stats["average_interest_rate"] >= 0
        assert stats["active_loan_count"] >= 0
        assert stats["delinquent_loan_count"] >= 0
        assert stats["total_payments_this_period"] >= 0
        assert stats["total_loan_count"] >= 0

    def test_portfolio_stats_with_loans(self, client, pm_token):
        """GET /portfolio after creating loans returns non-zero stats."""
        # Create a loan (starts in Pending status)
        loan_payload = {
            "borrower_name": "Stats Borrower",
            "principal": 50000.00,
            "interest_rate": 6.5,
            "loan_term_months": 36,
            "start_date": "2024-01-15",
        }
        create_resp = client.post(
            "/api/v1/loans/",
            json=loan_payload,
            headers=auth_headers(pm_token),
        )
        assert create_resp.status_code == 201
        loan_id = create_resp.json()["data"]["loan_id"]

        # Transition: Pending → Approved → Active
        resp = client.post(
            f"/api/v1/loans/{loan_id}/status",
            json={"status": "Approved"},
            headers=auth_headers(pm_token),
        )
        assert resp.status_code == 200

        resp = client.post(
            f"/api/v1/loans/{loan_id}/status",
            json={"status": "Active"},
            headers=auth_headers(pm_token),
        )
        assert resp.status_code == 200

        # Fetch portfolio stats
        response = client.get(
            "/api/v1/reports/portfolio",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 200
        data = response.json()
        stats = data["data"]
        assert stats["total_portfolio_value"] > 0
        assert stats["active_loan_count"] > 0


class TestCSVExport:
    """Tests for GET /api/v1/reports/export/csv."""

    def test_csv_export_empty(self, client, pm_token):
        """GET /export/csv with no loans returns 200 with headers and header row."""
        response = client.get(
            "/api/v1/reports/export/csv",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 200

        # Check Content-Disposition header with .csv extension
        content_disp = response.headers.get("content-disposition", "")
        assert ".csv" in content_disp
        assert "attachment" in content_disp

        # Parse CSV content — should have at least a header row
        content = response.content.decode("utf-8")
        reader = csv.reader(io.StringIO(content))
        rows = list(reader)
        assert len(rows) >= 1  # At least header row
        # Header row should contain expected column names
        header = rows[0]
        assert "loan_id" in header
        assert "borrower_name" in header

    def test_csv_export_with_data(self, client, pm_token):
        """GET /export/csv after creating a loan returns header + data rows."""
        # Create a loan first
        loan_payload = {
            "borrower_name": "CSV Export Test",
            "principal": 15000.00,
            "interest_rate": 5.0,
            "loan_term_months": 24,
            "start_date": "2024-03-01",
        }
        create_resp = client.post(
            "/api/v1/loans/",
            json=loan_payload,
            headers=auth_headers(pm_token),
        )
        assert create_resp.status_code == 201

        # Export CSV
        response = client.get(
            "/api/v1/reports/export/csv",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 200

        content = response.content.decode("utf-8")
        reader = csv.reader(io.StringIO(content))
        rows = list(reader)
        # Should have 1 header row + at least 1 data row
        assert len(rows) >= 2
        header = rows[0]
        assert "loan_id" in header
        # Data rows should have the same number of columns as header
        for data_row in rows[1:]:
            assert len(data_row) == len(header)

    def test_csv_export_columns_filter(self, client, pm_token):
        """GET /export/csv with ?columns=loan_id,borrower_name returns only those columns."""
        response = client.get(
            "/api/v1/reports/export/csv?columns=loan_id,borrower_name",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 200

        content = response.content.decode("utf-8")
        reader = csv.reader(io.StringIO(content))
        rows = list(reader)
        assert len(rows) >= 1
        header = rows[0]
        assert header == ["loan_id", "borrower_name"]


class TestXLSXExport:
    """Tests for GET /api/v1/reports/export/xlsx."""

    def test_xlsx_export_response(self, client, pm_token):
        """GET /export/xlsx returns 200 with correct content type and disposition."""
        response = client.get(
            "/api/v1/reports/export/xlsx",
            headers=auth_headers(pm_token),
        )
        assert response.status_code == 200

        # Check Content-Type contains spreadsheetml
        content_type = response.headers.get("content-type", "")
        assert "spreadsheetml" in content_type

        # Check Content-Disposition header has .xlsx extension
        content_disp = response.headers.get("content-disposition", "")
        assert ".xlsx" in content_disp
        assert "attachment" in content_disp


class TestReportsAuth:
    """Tests for authentication requirements on report endpoints."""

    def test_reports_require_auth(self, client):
        """GET /reports/portfolio without token returns 401."""
        response = client.get("/api/v1/reports/portfolio")
        assert response.status_code == 401
