"""
Portfolio Event repository for the Loan Management System.

Manages the portfolio_events table — records every event that modifies a
borrower's portfolio principal (disbursements, removals, repayments, etc.).

All queries use parameterized SQLAlchemy text() — no string interpolation.
Callers are responsible for session commit/rollback.
"""

from datetime import date
from typing import List

from sqlalchemy import text
from sqlalchemy.orm import Session


# ── Internal helpers ───────────────────────────────────────────────────────────

def _row_to_dict(row) -> dict:
    """Map a SQLAlchemy Row to a plain dict with all column values."""
    return {
        "event_id": row.event_id,
        "borrower_id": row.borrower_id,
        "event_type": row.event_type,
        "event_date": row.event_date,
        "amount": row.amount,
        "reference_loan_id": row.reference_loan_id,
        "description": row.description,
        "created_by": row.created_by,
        "created_at": row.created_at,
    }


# ── Public API ─────────────────────────────────────────────────────────────────

def insert_event(session: Session, borrower_id: int, event_data: dict) -> int:
    """
    Insert a portfolio event record.

    Required keys in event_data: event_type, event_date, created_by
    Optional keys: amount, reference_loan_id, description

    Returns the newly created event_id.

    Does NOT commit — caller is responsible for session commit/rollback.
    """
    result = session.execute(
        text("""
            INSERT INTO portfolio_events (
                borrower_id,
                event_type,
                event_date,
                amount,
                reference_loan_id,
                description,
                created_by
            ) VALUES (
                :borrower_id,
                :event_type,
                :event_date,
                :amount,
                :reference_loan_id,
                :description,
                :created_by
            )
        """),
        {
            "borrower_id": borrower_id,
            "event_type": event_data["event_type"],
            "event_date": str(event_data["event_date"]),
            "amount": event_data.get("amount"),
            "reference_loan_id": event_data.get("reference_loan_id"),
            "description": event_data.get("description"),
            "created_by": event_data["created_by"],
        },
    )
    return result.lastrowid


def list_events(session: Session, borrower_id: int) -> List[dict]:
    """
    List all portfolio events for a borrower ordered by (event_date, created_at)
    for deterministic same-day ordering.

    Returns a list of dicts with all column values (including events for deleted loans).
    Use list_active_events() to exclude events tied to soft-deleted loans.
    """
    rows = session.execute(
        text("""
            SELECT * FROM portfolio_events
            WHERE borrower_id = :borrower_id
            ORDER BY event_date ASC, created_at ASC
        """),
        {"borrower_id": borrower_id},
    ).fetchall()
    return [_row_to_dict(r) for r in rows]


def list_active_events(session: Session, borrower_id: int) -> List[dict]:
    """
    List portfolio events for a borrower, excluding events whose
    reference_loan_id points to a soft-deleted loan.

    Use this for report generation and projection calculations where
    deleted loan events should not contribute to balances.

    Returns a list of dicts ordered by (event_date, created_at).
    """
    rows = session.execute(
        text("""
            SELECT pe.* FROM portfolio_events pe
            LEFT JOIN loans l ON pe.reference_loan_id = l.loan_id
            WHERE pe.borrower_id = :borrower_id
              AND (pe.reference_loan_id IS NULL OR l.is_deleted = 0)
            ORDER BY pe.event_date ASC, pe.created_at ASC
        """),
        {"borrower_id": borrower_id},
    ).fetchall()
    return [_row_to_dict(r) for r in rows]


def get_events_in_range(
    session: Session, borrower_id: int, start: date, end: date
) -> List[dict]:
    """
    Get portfolio events within a date range (inclusive) for schedule generation.

    Returns events where event_date >= start AND event_date <= end,
    ordered by (event_date, created_at) for deterministic ordering.
    Excludes events whose reference_loan_id points to a soft-deleted loan.
    """
    rows = session.execute(
        text("""
            SELECT pe.* FROM portfolio_events pe
            LEFT JOIN loans l ON pe.reference_loan_id = l.loan_id
            WHERE pe.borrower_id = :borrower_id
              AND pe.event_date >= :start
              AND pe.event_date <= :end
              AND (pe.reference_loan_id IS NULL OR l.is_deleted = 0)
            ORDER BY pe.event_date ASC, pe.created_at ASC
        """),
        {
            "borrower_id": borrower_id,
            "start": str(start),
            "end": str(end),
        },
    ).fetchall()
    return [_row_to_dict(r) for r in rows]
