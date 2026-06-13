"""
Amortization schedule repository.

All queries use parameterized SQLAlchemy text() — no string interpolation.
Callers are responsible for session commit/rollback.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, List

from sqlalchemy import text
from sqlalchemy.orm import Session


# ── Dataclass ──────────────────────────────────────────────────────────────────

@dataclass
class ScheduleRow:
    schedule_id: int
    loan_id: int
    payment_number: int
    payment_date: Any          # date | str (SQLite may return str)
    opening_balance: Decimal
    principal_payment: Decimal
    interest_payment: Decimal
    total_payment: Decimal
    closing_balance: Decimal
    is_paid: bool


# ── Internal helpers ───────────────────────────────────────────────────────────

def _row_to_schedule(row) -> ScheduleRow:
    """Map a SQLAlchemy Row to a ScheduleRow dataclass."""
    return ScheduleRow(
        schedule_id=row.schedule_id,
        loan_id=row.loan_id,
        payment_number=row.payment_number,
        payment_date=row.payment_date,
        opening_balance=Decimal(str(row.opening_balance)),
        principal_payment=Decimal(str(row.principal_payment)),
        interest_payment=Decimal(str(row.interest_payment)),
        total_payment=Decimal(str(row.total_payment)),
        closing_balance=Decimal(str(row.closing_balance)),
        is_paid=bool(row.is_paid),
    )


# ── Public API ─────────────────────────────────────────────────────────────────

def insert_schedule(session: Session, loan_id: int, schedule: list) -> None:
    """
    Insert all rows of an amortization schedule for a loan.

    Each entry in *schedule* can be a dict or a dataclass object (e.g. from
    backend.business_logic.amortization.ScheduleRow). Does NOT commit.
    """
    for row in schedule:
        # Accept both dicts and dataclass/object instances
        if isinstance(row, dict):
            data = row
        else:
            data = row.__dict__

        session.execute(
            text("""
                INSERT INTO amortization_schedule
                    (loan_id, payment_number, payment_date, opening_balance,
                     principal_payment, interest_payment, total_payment,
                     closing_balance, is_paid)
                VALUES
                    (:loan_id, :payment_number, :payment_date, :opening_balance,
                     :principal_payment, :interest_payment, :total_payment,
                     :closing_balance, :is_paid)
            """),
            {
                "loan_id":           loan_id,
                "payment_number":    data["payment_number"],
                "payment_date":      str(data["payment_date"]),
                "opening_balance":   str(data["opening_balance"]),
                "principal_payment": str(data["principal_payment"]),
                "interest_payment":  str(data["interest_payment"]),
                "total_payment":     str(data["total_payment"]),
                "closing_balance":   str(data["closing_balance"]),
                "is_paid":           data.get("is_paid", False),
            },
        )


def get_schedule(session: Session, loan_id: int) -> List[ScheduleRow]:
    """Fetch the full amortization schedule for a loan, ordered by payment_number."""
    rows = session.execute(
        text("""
            SELECT * FROM amortization_schedule
            WHERE loan_id = :loan_id
            ORDER BY payment_number ASC
        """),
        {"loan_id": loan_id},
    ).fetchall()
    return [_row_to_schedule(r) for r in rows]


def mark_paid(session: Session, schedule_id: int) -> None:
    """Mark a schedule row as paid by schedule_id. Does NOT commit."""
    session.execute(
        text("UPDATE amortization_schedule SET is_paid = TRUE WHERE schedule_id = :schedule_id"),
        {"schedule_id": schedule_id},
    )


def mark_paid_by_loan_and_number(session: Session, loan_id: int, payment_number: int) -> None:
    """Mark a schedule row as paid by loan_id + payment_number. Does NOT commit."""
    session.execute(
        text("""
            UPDATE amortization_schedule SET is_paid = TRUE
            WHERE loan_id = :loan_id AND payment_number = :payment_number
        """),
        {"loan_id": loan_id, "payment_number": payment_number},
    )


def delete_schedule(session: Session, loan_id: int) -> None:
    """Delete all schedule rows for a loan (used when regenerating). Does NOT commit."""
    session.execute(
        text("DELETE FROM amortization_schedule WHERE loan_id = :loan_id"),
        {"loan_id": loan_id},
    )
