"""
Integration tests for payment processing endpoints.

Validates: Requirements 5.3, 5.5, 5.8
"""

from datetime import date

import pytest

from test.conftest import auth_headers


# ── Helper ────────────────────────────────────────────────────────────────────


def create_active_loan(client, token, principal=10000.0, interest_rate=5.0, term_months=12):
    """
    Create a loan and transition it to Active status.

    Steps:
        1. POST /api/v1/loans → creates loan in Pending status
        2. POST /api/v1/loans/{id}/status → Pending → Approved
        3. POST /api/v1/loans/{id}/status → Approved → Active

    Returns the loan_id of the active loan.
    """
    headers = auth_headers(token)

    # Step 1: Create loan
    create_resp = client.post(
        "/api/v1/loans",
        json={
            "borrower_name": "Test Borrower",
            "borrower_email": "borrower@example.com",
            "principal": principal,
            "interest_rate": interest_rate,
            "loan_term_months": term_months,
            "start_date": "2025-01-01",
        },
        headers=headers,
    )
    assert create_resp.status_code == 201, f"Loan creation failed: {create_resp.json()}"
    loan_id = create_resp.json()["data"]["loan_id"]

    # Step 2: Pending → Approved
    approve_resp = client.post(
        f"/api/v1/loans/{loan_id}/status",
        json={"status": "Approved"},
        headers=headers,
    )
    assert approve_resp.status_code == 200, f"Approve failed: {approve_resp.json()}"

    # Step 3: Approved → Active
    activate_resp = client.post(
        f"/api/v1/loans/{loan_id}/status",
        json={"status": "Active"},
        headers=headers,
    )
    assert activate_resp.status_code == 200, f"Activate failed: {activate_resp.json()}"

    return loan_id


# ── Tests ─────────────────────────────────────────────────────────────────────


class TestRecordPayment:
    """Tests for POST /api/v1/loans/{id}/payments."""

    def test_record_payment_success(self, client, pm_token):
        """Record a payment on an active loan → 201, response has receipt_number."""
        loan_id = create_active_loan(client, pm_token)
        headers = auth_headers(pm_token)

        resp = client.post(
            f"/api/v1/loans/{loan_id}/payments",
            json={
                "amount": 500.00,
                "payment_date": "2025-02-01",
                "payment_method": "Bank_Transfer",
            },
            headers=headers,
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["success"] is True
        assert "receipt_number" in data["data"]
        assert len(data["data"]["receipt_number"]) > 0

    def test_record_payment_balance_decreases(self, client, pm_token):
        """Record a payment, then GET loan detail → current_balance < original."""
        loan_id = create_active_loan(client, pm_token, principal=10000.0)
        headers = auth_headers(pm_token)

        # Get original balance
        loan_resp = client.get(f"/api/v1/loans/{loan_id}", headers=headers)
        original_balance = float(loan_resp.json()["data"]["current_balance"])

        # Record a payment
        client.post(
            f"/api/v1/loans/{loan_id}/payments",
            json={
                "amount": 1000.00,
                "payment_date": "2025-02-01",
                "payment_method": "Cash",
            },
            headers=headers,
        )

        # Verify balance decreased
        loan_resp_after = client.get(f"/api/v1/loans/{loan_id}", headers=headers)
        new_balance = float(loan_resp_after.json()["data"]["current_balance"])
        assert new_balance < original_balance

    def test_record_payment_invalid_method(self, client, pm_token):
        """POST with payment_method='Bitcoin' → 400."""
        loan_id = create_active_loan(client, pm_token)
        headers = auth_headers(pm_token)

        resp = client.post(
            f"/api/v1/loans/{loan_id}/payments",
            json={
                "amount": 500.00,
                "payment_date": "2025-02-01",
                "payment_method": "Bitcoin",
            },
            headers=headers,
        )
        assert resp.status_code == 400

    def test_record_payment_amount_zero(self, client, pm_token):
        """POST with amount=0 → 400."""
        loan_id = create_active_loan(client, pm_token)
        headers = auth_headers(pm_token)

        resp = client.post(
            f"/api/v1/loans/{loan_id}/payments",
            json={
                "amount": 0,
                "payment_date": "2025-02-01",
                "payment_method": "Cash",
            },
            headers=headers,
        )
        assert resp.status_code == 400

    def test_record_payment_exceeds_balance(self, client, pm_token):
        """POST with amount > current_balance → 422."""
        loan_id = create_active_loan(client, pm_token, principal=1000.0)
        headers = auth_headers(pm_token)

        resp = client.post(
            f"/api/v1/loans/{loan_id}/payments",
            json={
                "amount": 99999.00,
                "payment_date": "2025-02-01",
                "payment_method": "Cash",
            },
            headers=headers,
        )
        assert resp.status_code == 422

    def test_final_payment_triggers_paid_off(self, client, pm_token):
        """Pay the full amount of a small loan → loan status becomes Paid_Off."""
        # Create a $100 loan at 0% interest for 1 month
        loan_id = create_active_loan(
            client, pm_token, principal=100.0, interest_rate=0.0, term_months=1
        )
        headers = auth_headers(pm_token)

        # Pay the full $100
        resp = client.post(
            f"/api/v1/loans/{loan_id}/payments",
            json={
                "amount": 100.00,
                "payment_date": "2025-02-01",
                "payment_method": "Check",
            },
            headers=headers,
        )
        assert resp.status_code == 201

        # Verify loan status is now Paid_Off
        loan_resp = client.get(f"/api/v1/loans/{loan_id}", headers=headers)
        assert loan_resp.json()["data"]["status"] == "Paid_Off"


class TestListAndGetPayments:
    """Tests for GET /api/v1/loans/{id}/payments and GET /payments/{pid}."""

    def test_list_payments(self, client, pm_token):
        """Record 2 payments, GET /payments → returns 2 items."""
        loan_id = create_active_loan(client, pm_token, principal=10000.0)
        headers = auth_headers(pm_token)

        # Record first payment
        client.post(
            f"/api/v1/loans/{loan_id}/payments",
            json={
                "amount": 500.00,
                "payment_date": "2025-02-01",
                "payment_method": "Cash",
            },
            headers=headers,
        )

        # Record second payment
        client.post(
            f"/api/v1/loans/{loan_id}/payments",
            json={
                "amount": 500.00,
                "payment_date": "2025-03-01",
                "payment_method": "Bank_Transfer",
            },
            headers=headers,
        )

        # List payments
        list_resp = client.get(f"/api/v1/loans/{loan_id}/payments", headers=headers)
        assert list_resp.status_code == 200
        items = list_resp.json()["data"]["items"]
        assert len(items) == 2

    def test_get_payment_receipt(self, client, pm_token):
        """Record payment, GET /payments/{pid} → returns correct details."""
        loan_id = create_active_loan(client, pm_token)
        headers = auth_headers(pm_token)

        # Record a payment
        pay_resp = client.post(
            f"/api/v1/loans/{loan_id}/payments",
            json={
                "amount": 750.00,
                "payment_date": "2025-02-01",
                "payment_method": "Credit_Card",
            },
            headers=headers,
        )
        assert pay_resp.status_code == 201
        payment_id = pay_resp.json()["data"]["payment_id"]

        # Get payment receipt
        receipt_resp = client.get(
            f"/api/v1/loans/{loan_id}/payments/{payment_id}",
            headers=headers,
        )
        assert receipt_resp.status_code == 200
        receipt = receipt_resp.json()["data"]
        assert receipt["payment_id"] == payment_id
        assert receipt["loan_id"] == loan_id
        assert float(receipt["amount"]) == 750.00
        assert receipt["payment_method"] == "Credit_Card"
        assert receipt["receipt_number"] is not None
