"""
End-to-end smoke test — full API workflow.

Tests the complete flow: login → create loan → approve → activate →
record payment → verify balance → change status → export CSV → logout.

Validates: Requirements 1.4, 4.4, 5.5, 6.3, 8.5
"""

import csv
import io

import pytest

from test.conftest import auth_headers


class TestEndToEndSmoke:
    """Full end-to-end workflow test."""

    def test_full_workflow(self, client):
        """Exercise the complete loan management workflow end-to-end."""

        # ── Step 1: Login ─────────────────────────────────────────────────────
        login_resp = client.post(
            "/api/v1/auth/login",
            json={"username": "testuser", "password": "password123"},
        )
        assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
        token = login_resp.json()["data"]["token"]
        headers = auth_headers(token)

        # ── Step 2: Create a loan ─────────────────────────────────────────────
        create_resp = client.post(
            "/api/v1/loans/",
            json={
                "borrower_name": "Smoke Test Borrower",
                "borrower_email": "smoke@example.com",
                "principal": 5000.00,
                "interest_rate": 5.0,
                "loan_term_months": 12,
                "start_date": "2025-01-01",
                "notes": "End-to-end smoke test loan",
            },
            headers=headers,
        )
        assert create_resp.status_code == 201, f"Create loan failed: {create_resp.text}"
        loan = create_resp.json()["data"]
        loan_id = loan["loan_id"]
        assert loan["status"] == "Pending"
        assert float(loan["principal"]) == 5000.00

        # ── Step 3: Approve the loan ──────────────────────────────────────────
        approve_resp = client.post(
            f"/api/v1/loans/{loan_id}/status",
            json={"status": "Approved"},
            headers=headers,
        )
        assert approve_resp.status_code == 200
        assert approve_resp.json()["data"]["status"] == "Approved"

        # ── Step 4: Activate the loan ─────────────────────────────────────────
        activate_resp = client.post(
            f"/api/v1/loans/{loan_id}/status",
            json={"status": "Active"},
            headers=headers,
        )
        assert activate_resp.status_code == 200
        assert activate_resp.json()["data"]["status"] == "Active"

        # ── Step 5: Record a payment ──────────────────────────────────────────
        payment_resp = client.post(
            f"/api/v1/loans/{loan_id}/payments",
            json={
                "amount": 500.00,
                "payment_date": "2025-02-01",
                "payment_method": "Bank_Transfer",
            },
            headers=headers,
        )
        assert payment_resp.status_code == 201, f"Payment failed: {payment_resp.text}"
        payment = payment_resp.json()["data"]
        assert "receipt_number" in payment
        assert float(payment["amount"]) == 500.00

        # ── Step 6: Verify balance decreased ──────────────────────────────────
        detail_resp = client.get(f"/api/v1/loans/{loan_id}", headers=headers)
        assert detail_resp.status_code == 200
        updated_loan = detail_resp.json()["data"]
        assert float(updated_loan["current_balance"]) < 5000.00

        # ── Step 7: Verify amortization endpoint returns 410 (deprecated) ────
        amort_resp = client.get(f"/api/v1/loans/{loan_id}/amortization", headers=headers)
        assert amort_resp.status_code == 410
        amort_body = amort_resp.json()
        assert amort_body["code"] == "DEPRECATED_ENDPOINT"

        # ── Step 8: Export CSV ────────────────────────────────────────────────
        csv_resp = client.get("/api/v1/reports/export/csv", headers=headers)
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.headers.get("content-type", "")
        content = csv_resp.content.decode("utf-8")
        reader = csv.reader(io.StringIO(content))
        rows = list(reader)
        assert len(rows) >= 2  # header + at least 1 data row

        # ── Step 9: Export XLSX ───────────────────────────────────────────────
        xlsx_resp = client.get("/api/v1/reports/export/xlsx", headers=headers)
        assert xlsx_resp.status_code == 200
        assert "spreadsheetml" in xlsx_resp.headers.get("content-type", "")

        # ── Step 10: Portfolio stats ──────────────────────────────────────────
        stats_resp = client.get("/api/v1/reports/portfolio", headers=headers)
        assert stats_resp.status_code == 200
        stats = stats_resp.json()["data"]
        assert stats["active_loan_count"] >= 1
        assert stats["total_portfolio_value"] > 0

        # ── Step 11: Logout ───────────────────────────────────────────────────
        logout_resp = client.post("/api/v1/auth/logout", headers=headers)
        assert logout_resp.status_code == 200

        # ── Step 12: Verify token is revoked ──────────────────────────────────
        me_resp = client.get("/api/v1/auth/me", headers=headers)
        assert me_resp.status_code == 401
