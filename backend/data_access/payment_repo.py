"""
Payment repository for the Loan Management System.

All queries use parameterized SQLAlchemy text() — no string interpolation.
Callers are responsible for session commit/rollback.
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session


@dataclass
class Payment:
    payment_id: int
    loan_id: int
    recorded_by: int
    amount: Decimal
    principal_applied: Decimal
    interest_applied: Decimal
    payment_date: Any          # date | str
    payment_method: str
    receipt_number: str
    recorded_at: Any           # datetime | str


def _row_to_payment(row) -> Payment:
    """Map a SQLAlchemy Row to a Payment dataclass."""
    return Payment(
        payment_id=row.payment_id,
        loan_id=row.loan_id,
        recorded_by=row.recorded_by,
        amount=Decimal(str(row.amount)),
        principal_applied=Decimal(str(row.principal_applied)),
        interest_applied=Decimal(str(row.interest_applied)),
        payment_date=row.payment_date,
        payment_method=row.payment_method,
        receipt_number=row.receipt_number,
        recorded_at=row.recorded_at,
    )


def _generate_receipt_number(loan_id: int) -> str:
    """Generate a unique receipt number: REC-{loan_id}-{uuid4_short}."""
    short_uuid = uuid.uuid4().hex[:8]
    return f"REC-{loan_id}-{short_uuid}"


def insert(session: Session, payment_data: dict) -> Payment:
    """
    Insert a new payment record. Auto-generates receipt_number.
    Does NOT commit.

    Required keys in payment_data:
        loan_id, recorded_by, amount, principal_applied, interest_applied,
        payment_date, payment_method
    """
    receipt_number = _generate_receipt_number(payment_data["loan_id"])

    result = session.execute(
        text("""
            INSERT INTO payments
                (loan_id, recorded_by, amount, principal_applied, interest_applied,
                 payment_date, payment_method, receipt_number)
            VALUES
                (:loan_id, :recorded_by, :amount, :principal_applied, :interest_applied,
                 :payment_date, :payment_method, :receipt_number)
        """),
        {
            "loan_id":           payment_data["loan_id"],
            "recorded_by":       payment_data["recorded_by"],
            "amount":            str(payment_data["amount"]),
            "principal_applied": str(payment_data["principal_applied"]),
            "interest_applied":  str(payment_data["interest_applied"]),
            "payment_date":      str(payment_data["payment_date"]),
            "payment_method":    payment_data["payment_method"],
            "receipt_number":    receipt_number,
        },
    )

    new_id = result.lastrowid
    payment = get_by_id(session, new_id)
    if payment is None:
        raise RuntimeError(f"Failed to retrieve newly inserted payment (id={new_id})")
    return payment


def list_by_loan(session: Session, loan_id: int) -> List[Payment]:
    """Fetch all payments for a loan, ordered by recorded_at DESC."""
    rows = session.execute(
        text("""
            SELECT * FROM payments
            WHERE loan_id = :loan_id
            ORDER BY recorded_at DESC
        """),
        {"loan_id": loan_id},
    ).fetchall()
    return [_row_to_payment(r) for r in rows]


def get_by_id(session: Session, payment_id: int) -> Optional[Payment]:
    """Fetch a single payment by primary key."""
    row = session.execute(
        text("SELECT * FROM payments WHERE payment_id = :payment_id"),
        {"payment_id": payment_id},
    ).fetchone()
    return _row_to_payment(row) if row else None
