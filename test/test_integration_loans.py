"""
Integration tests for Loan CRUD, status transitions, and amortization endpoints.

Validates Requirements: 2.2, 4.2, 4.8, 6.2, 6.3
"""

import pytest
from test.conftest import auth_headers


# ── Helpers ────────────────────────────────────────────────────────────────────

LOAN_PAYLOAD = {
    "borrower_name": "Test Borrower",
    "principal": 10000.00,
    "interest_rate": 5.0,
    "loan_term_months": 12,
    "start_date": "2025-01-15",
    "borrower_email": "test@example.com",
    "borrower_phone": "+1-555-0101",
    "notes": "Integration test loan",
}


def create_loan(client, token, **overrides):
    """Helper to create a loan and return the response data."""
    payload = {**LOAN_PAYLOAD, **overrides}
    resp = client.post("/api/v1/loans/", json=payload, headers=auth_headers(token))
    assert resp.status_code == 201, f"Loan creation failed: {resp.text}"
    return resp.json()["data"]


# ── Tests ──────────────────────────────────────────────────────────────────────


class TestCreateLoan:
    """POST /api/v1/loans — Requirement 4.2"""

    def test_create_loan(self, client, pm_token):
        """Create a loan with valid data → 201, response has loan_id and correct fields."""
        resp = client.post(
            "/api/v1/loans/",
            json=LOAN_PAYLOAD,
            headers=auth_headers(pm_token),
        )
        assert resp.status_code == 201
        data = resp.json()["data"]

        assert "loan_id" in data
        assert data["borrower_name"] == LOAN_PAYLOAD["borrower_name"]
        assert float(data["principal"]) == LOAN_PAYLOAD["principal"]
        assert float(data["interest_rate"]) == LOAN_PAYLOAD["interest_rate"]
        assert data["loan_term_months"] == LOAN_PAYLOAD["loan_term_months"]
        assert data["status"] == "Pending"


class TestListLoans:
    """GET /api/v1/loans — Requirement 2.2"""

    def test_list_loans_empty(self, client, admin_token):
        """GET /api/v1/loans when no loans exist for a fresh user → 200, total=0."""
        # Use a dedicated user with no loans to test empty list
        from backend.data_access.db import SessionLocal
        from backend.utils.password_utils import hash_password
        from backend.utils.jwt_utils import create_token
        from sqlalchemy import text

        session = SessionLocal()
        try:
            session.execute(
                text("""
                    INSERT OR IGNORE INTO users (username, email, password_hash, role)
                    VALUES (:username, :email, :password_hash, :role)
                """),
                {
                    "username": "empty_pm",
                    "email": "empty_pm@test.com",
                    "password_hash": hash_password("pass"),
                    "role": "PORTFOLIO_MANAGER",
                },
            )
            session.commit()
            row = session.execute(
                text("SELECT user_id FROM users WHERE username = 'empty_pm'")
            ).fetchone()
            user_id = row.user_id
        finally:
            session.close()

        token = create_token(user_id, "PORTFOLIO_MANAGER")
        resp = client.get("/api/v1/loans/", headers=auth_headers(token))

        assert resp.status_code == 200
        body = resp.json()["data"]
        assert body["total"] == 0
        assert body["items"] == []

    def test_list_loans_after_create(self, client, pm_token):
        """Create a loan, then list → total >= 1."""
        create_loan(client, pm_token, borrower_name="List Test Borrower")

        resp = client.get("/api/v1/loans/", headers=auth_headers(pm_token))
        assert resp.status_code == 200
        body = resp.json()["data"]
        assert body["total"] >= 1

    def test_list_loans_pagination(self, client, pm_token):
        """Create multiple loans, paginate with page_size=1 → correct page count."""
        # Ensure at least 2 loans exist
        create_loan(client, pm_token, borrower_name="Pagination A")
        create_loan(client, pm_token, borrower_name="Pagination B")

        resp = client.get(
            "/api/v1/loans/",
            params={"page_size": 1, "page": 1},
            headers=auth_headers(pm_token),
        )
        assert resp.status_code == 200
        body = resp.json()["data"]
        assert body["page_size"] == 1
        assert len(body["items"]) == 1
        assert body["total_pages"] >= 2

    def test_list_loans_filter_by_status(self, client, pm_token):
        """Create loans, filter by status → only matching returned."""
        # All freshly created loans are 'Pending'
        create_loan(client, pm_token, borrower_name="Filter Status Borrower")

        resp = client.get(
            "/api/v1/loans/",
            params={"status": "Pending"},
            headers=auth_headers(pm_token),
        )
        assert resp.status_code == 200
        body = resp.json()["data"]
        assert body["total"] >= 1
        for item in body["items"]:
            assert item["status"] == "Pending"

        # Filter by a status with no loans
        resp2 = client.get(
            "/api/v1/loans/",
            params={"status": "Default"},
            headers=auth_headers(pm_token),
        )
        assert resp2.status_code == 200
        body2 = resp2.json()["data"]
        assert body2["total"] == 0


class TestGetLoanDetail:
    """GET /api/v1/loans/{id} — Requirement 2.2"""

    def test_get_loan_detail(self, client, pm_token):
        """GET /api/v1/loans/{id} → 200, correct loan data."""
        loan = create_loan(client, pm_token, borrower_name="Detail Borrower")
        loan_id = loan["loan_id"]

        resp = client.get(f"/api/v1/loans/{loan_id}", headers=auth_headers(pm_token))
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["loan_id"] == loan_id
        assert data["borrower_name"] == "Detail Borrower"

    def test_get_loan_not_found(self, client, pm_token):
        """GET /api/v1/loans/99999 → 404."""
        resp = client.get("/api/v1/loans/99999", headers=auth_headers(pm_token))
        assert resp.status_code == 404


class TestEditLoan:
    """PATCH /api/v1/loans/{id} — Requirements 4.8"""

    def test_edit_loan_non_active(self, client, pm_token):
        """PATCH non-active loan with any field → 200."""
        loan = create_loan(client, pm_token, borrower_name="Edit Non-Active")
        loan_id = loan["loan_id"]

        # Loan is Pending — all fields should be editable
        resp = client.patch(
            f"/api/v1/loans/{loan_id}",
            json={"principal": 20000.00, "notes": "Updated notes"},
            headers=auth_headers(pm_token),
        )
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert float(data["principal"]) == 20000.00
        assert data["notes"] == "Updated notes"

    def test_edit_active_loan_restricted_fields(self, client, pm_token):
        """Create, approve, activate loan; PATCH with principal → 422."""
        loan = create_loan(client, pm_token, borrower_name="Active Restricted")
        loan_id = loan["loan_id"]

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

        # Now try editing a restricted field (principal) on the Active loan
        resp = client.patch(
            f"/api/v1/loans/{loan_id}",
            json={"principal": 50000.00},
            headers=auth_headers(pm_token),
        )
        assert resp.status_code == 422

    def test_edit_active_loan_allowed_fields(self, client, pm_token):
        """PATCH active loan with notes → 200."""
        loan = create_loan(client, pm_token, borrower_name="Active Allowed")
        loan_id = loan["loan_id"]

        # Transition: Pending → Approved → Active
        client.post(
            f"/api/v1/loans/{loan_id}/status",
            json={"status": "Approved"},
            headers=auth_headers(pm_token),
        )
        client.post(
            f"/api/v1/loans/{loan_id}/status",
            json={"status": "Active"},
            headers=auth_headers(pm_token),
        )

        # Edit an allowed field (notes)
        resp = client.patch(
            f"/api/v1/loans/{loan_id}",
            json={"notes": "Updated note on active loan"},
            headers=auth_headers(pm_token),
        )
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["notes"] == "Updated note on active loan"


class TestChangeStatus:
    """POST /api/v1/loans/{id}/status — Requirements 6.2, 6.3"""

    def test_change_status_valid(self, client, pm_token):
        """POST /status Pending→Approved → 200."""
        loan = create_loan(client, pm_token, borrower_name="Status Valid")
        loan_id = loan["loan_id"]

        resp = client.post(
            f"/api/v1/loans/{loan_id}/status",
            json={"status": "Approved"},
            headers=auth_headers(pm_token),
        )
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["status"] == "Approved"

    def test_change_status_invalid(self, client, pm_token):
        """POST /status Pending→Active → 422 (invalid transition)."""
        loan = create_loan(client, pm_token, borrower_name="Status Invalid")
        loan_id = loan["loan_id"]

        resp = client.post(
            f"/api/v1/loans/{loan_id}/status",
            json={"status": "Active"},
            headers=auth_headers(pm_token),
        )
        assert resp.status_code == 422


class TestDeleteLoan:
    """DELETE /api/v1/loans/{id} — Admin-only"""

    def test_delete_loan_admin(self, client, admin_token):
        """DELETE with admin token → 200."""
        # Admin creates via the PM token first, then deletes
        # Actually admin should also be able to create — let's use admin token
        loan = create_loan(client, admin_token, borrower_name="Delete Admin")
        loan_id = loan["loan_id"]

        resp = client.delete(
            f"/api/v1/loans/{loan_id}",
            headers=auth_headers(admin_token),
        )
        assert resp.status_code == 200

        # Verify the loan is no longer accessible
        resp2 = client.get(
            f"/api/v1/loans/{loan_id}",
            headers=auth_headers(admin_token),
        )
        assert resp2.status_code == 404

    def test_delete_loan_non_admin(self, client, pm_token):
        """DELETE with PM token → 403."""
        loan = create_loan(client, pm_token, borrower_name="Delete PM")
        loan_id = loan["loan_id"]

        resp = client.delete(
            f"/api/v1/loans/{loan_id}",
            headers=auth_headers(pm_token),
        )
        assert resp.status_code == 403


class TestAmortizationSchedule:
    """GET /api/v1/loans/{id}/amortization - deprecated, returns 410 Gone"""

    def test_get_amortization_schedule_returns_410(self, client, pm_token):
        """GET amortization → 410 Gone (deprecated endpoint)."""
        resp = client.get(
            "/api/v1/loans/1/amortization",
            headers=auth_headers(pm_token),
        )
        assert resp.status_code == 410
        body = resp.json()
        assert body["code"] == "DEPRECATED_ENDPOINT"
        assert "portfolio-level amortization" in body["message"]
