"""
Portfolio Amortization repository for the Loan Management System.

Manages the portfolio_amortization table — stores the generated amortization
schedule at the portfolio level with monthly + event-driven entries.

All queries use parameterized SQLAlchemy text() — no string interpolation.
Callers are responsible for session commit/rollback.
"""

from typing import List

from sqlalchemy import text
from sqlalchemy.orm import Session


# ── Public API ─────────────────────────────────────────────────────────────────

def replace_schedule(session: Session, borrower_id: int, entries: List[dict]) -> None:
    """
    Atomically replace the entire amortization schedule for a portfolio.

    Deletes all existing entries for the given borrower_id, then inserts
    the new entries. This implements the "full regeneration" strategy
    described in the design — avoids complex partial-update logic.

    Each entry dict should contain:
        - borrower_id (will be set from parameter)
        - entry_type: 'MONTHLY' or 'EVENT'
        - entry_date: date for this entry
        - opening_balance: Decimal balance at period start
        - interest_amount: Decimal interest for this sub-period
        - principal_change: Decimal net principal change (default 0)
        - closing_balance: Decimal balance at period end
        - event_id: optional int linking to portfolio_events

    Does NOT commit — caller is responsible for session commit/rollback.
    """
    # Step 1: Delete all existing schedule entries for this portfolio
    session.execute(
        text("DELETE FROM portfolio_amortization WHERE borrower_id = :borrower_id"),
        {"borrower_id": borrower_id},
    )

    # Step 2: Insert new entries
    for entry in entries:
        session.execute(
            text("""
                INSERT INTO portfolio_amortization (
                    borrower_id,
                    entry_type,
                    entry_date,
                    opening_balance,
                    interest_amount,
                    principal_change,
                    closing_balance,
                    event_id
                ) VALUES (
                    :borrower_id,
                    :entry_type,
                    :entry_date,
                    :opening_balance,
                    :interest_amount,
                    :principal_change,
                    :closing_balance,
                    :event_id
                )
            """),
            {
                "borrower_id": borrower_id,
                "entry_type": entry["entry_type"],
                "entry_date": str(entry["entry_date"]),
                "opening_balance": str(entry["opening_balance"]),
                "interest_amount": str(entry["interest_amount"]),
                "principal_change": str(entry.get("principal_change", 0)),
                "closing_balance": str(entry["closing_balance"]),
                "event_id": entry.get("event_id"),
            },
        )


def get_schedule(session: Session, borrower_id: int) -> List[dict]:
    """
    Retrieve the current portfolio amortization schedule ordered by entry_date.

    Returns a list of dicts with keys matching the table columns.
    """
    rows = session.execute(
        text("""
            SELECT
                entry_id,
                borrower_id,
                entry_type,
                entry_date,
                opening_balance,
                interest_amount,
                principal_change,
                closing_balance,
                event_id,
                created_at
            FROM portfolio_amortization
            WHERE borrower_id = :borrower_id
            ORDER BY entry_date ASC, entry_id ASC
        """),
        {"borrower_id": borrower_id},
    ).fetchall()

    return [
        {
            "entry_id": row.entry_id,
            "borrower_id": row.borrower_id,
            "entry_type": row.entry_type,
            "entry_date": row.entry_date,
            "opening_balance": row.opening_balance,
            "interest_amount": row.interest_amount,
            "principal_change": row.principal_change,
            "closing_balance": row.closing_balance,
            "event_id": row.event_id,
            "created_at": row.created_at,
        }
        for row in rows
    ]
