"""
Accrual Ledger repository for the Loan Management System.

Manages the accrual_ledger table — records every accrual period for a borrower,
providing a complete audit trail of daily pro-rata compounded interest.

All queries use parameterized SQLAlchemy text() — no string interpolation.
Callers are responsible for session commit/rollback.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session


# ── Dataclasses ────────────────────────────────────────────────────────────────

@dataclass
class AccrualPeriodRow:
    """Represents a single accrual ledger entry as stored in the database."""
    ledger_id: int
    borrower_id: int
    period_start_date: Any       # date | str (SQLite may return str)
    period_end_date: Any         # date | str
    opening_principal: Decimal
    daily_rate: Decimal
    days_in_period: int
    accrued_interest: Decimal
    capitalized_amount: Decimal
    closing_principal: Decimal
    trigger_event: str
    trigger_loan_id: Optional[int]
    created_at: Any              # datetime | str


# ── Internal helpers ───────────────────────────────────────────────────────────

def _row_to_accrual_period(row) -> AccrualPeriodRow:
    """Map a SQLAlchemy Row to an AccrualPeriodRow dataclass."""
    return AccrualPeriodRow(
        ledger_id=row.ledger_id,
        borrower_id=row.borrower_id,
        period_start_date=row.period_start_date,
        period_end_date=row.period_end_date,
        opening_principal=Decimal(str(row.opening_principal)),
        daily_rate=Decimal(str(row.daily_rate)),
        days_in_period=int(row.days_in_period),
        accrued_interest=Decimal(str(row.accrued_interest)),
        capitalized_amount=Decimal(str(row.capitalized_amount)),
        closing_principal=Decimal(str(row.closing_principal)),
        trigger_event=row.trigger_event,
        trigger_loan_id=row.trigger_loan_id,
        created_at=row.created_at,
    )


# ── Public API ─────────────────────────────────────────────────────────────────

def insert_period(session: Session, borrower_id: int, period) -> None:
    """
    Persist an AccrualPeriod record to the accrual_ledger table.

    The period object must have attributes: start_date, end_date,
    opening_principal, daily_rate, days, accrued_interest,
    capitalized_amount, closing_principal.

    Optionally, the period may have trigger_event and trigger_loan_id attributes.

    Does NOT commit — caller is responsible for session commit/rollback.
    """
    trigger_event = getattr(period, "trigger_event", "capitalization")
    trigger_loan_id = getattr(period, "trigger_loan_id", None)

    session.execute(
        text("""
            INSERT INTO accrual_ledger (
                borrower_id,
                period_start_date,
                period_end_date,
                opening_principal,
                daily_rate,
                days_in_period,
                accrued_interest,
                capitalized_amount,
                closing_principal,
                trigger_event,
                trigger_loan_id
            ) VALUES (
                :borrower_id,
                :period_start_date,
                :period_end_date,
                :opening_principal,
                :daily_rate,
                :days_in_period,
                :accrued_interest,
                :capitalized_amount,
                :closing_principal,
                :trigger_event,
                :trigger_loan_id
            )
        """),
        {
            "borrower_id": borrower_id,
            "period_start_date": str(period.start_date),
            "period_end_date": str(period.end_date),
            "opening_principal": str(period.opening_principal),
            "daily_rate": str(period.daily_rate),
            "days_in_period": period.days,
            "accrued_interest": str(period.accrued_interest),
            "capitalized_amount": str(period.capitalized_amount),
            "closing_principal": str(period.closing_principal),
            "trigger_event": trigger_event,
            "trigger_loan_id": trigger_loan_id,
        },
    )


def get_ledger(session: Session, borrower_id: int) -> List[AccrualPeriodRow]:
    """
    Retrieve all accrual periods for a borrower, ordered by period_start_date
    ascending, then by created_at ascending for same-date entries.
    """
    rows = session.execute(
        text("""
            SELECT * FROM accrual_ledger
            WHERE borrower_id = :borrower_id
            ORDER BY period_start_date ASC, created_at ASC
        """),
        {"borrower_id": borrower_id},
    ).fetchall()
    return [_row_to_accrual_period(r) for r in rows]


def get_ledger_range(
    session: Session, borrower_id: int, start: date, end: date
) -> List[AccrualPeriodRow]:
    """
    Retrieve accrual periods for a borrower within a date range (inclusive).

    Returns periods where period_start_date >= start AND period_end_date <= end,
    ordered by period_start_date ascending.
    """
    rows = session.execute(
        text("""
            SELECT * FROM accrual_ledger
            WHERE borrower_id = :borrower_id
              AND period_start_date >= :start
              AND period_end_date <= :end
            ORDER BY period_start_date ASC, created_at ASC
        """),
        {
            "borrower_id": borrower_id,
            "start": str(start),
            "end": str(end),
        },
    ).fetchall()
    return [_row_to_accrual_period(r) for r in rows]


def delete_ledger(session: Session, borrower_id: int) -> None:
    """
    Remove all accrual ledger entries for a borrower.

    Does NOT commit — caller is responsible for session commit/rollback.
    """
    session.execute(
        text("DELETE FROM accrual_ledger WHERE borrower_id = :borrower_id"),
        {"borrower_id": borrower_id},
    )
