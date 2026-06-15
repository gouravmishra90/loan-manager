"""
Borrower repository for the Loan Management System.

Manages the borrowers table — one master record per unique borrower.
All queries use parameterized SQLAlchemy text() — no string interpolation.
Callers are responsible for session commit/rollback.
"""

import math
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session


# ── Dataclasses ────────────────────────────────────────────────────────────────

@dataclass
class Borrower:
    borrower_id: int
    borrower_name: str
    email: Optional[str]
    phone: Optional[str]
    address: Optional[str]
    common_maturity_date: Optional[date]
    created_at: Any
    updated_at: Any


@dataclass
class BorrowerPortfolio:
    """Borrower with computed portfolio statistics."""
    borrower_id: int
    borrower_name: str
    email: Optional[str]
    phone: Optional[str]
    address: Optional[str]
    total_principal: float
    active_loan_count: int
    current_rate: Optional[float]
    current_rate_frequency: Optional[str]
    loan_start_date: Optional[Any]
    loan_end_date: Optional[Any]
    future_value: float
    created_at: Any
    updated_at: Any


@dataclass
class PagedResult:
    items: list
    total: int
    page: int
    page_size: int
    total_pages: int


# ── Internal helpers ───────────────────────────────────────────────────────────

def _row_to_borrower(row) -> Borrower:
    """Map a SQLAlchemy Row to a Borrower dataclass."""
    return Borrower(
        borrower_id=row.borrower_id,
        borrower_name=row.borrower_name,
        email=row.email,
        phone=row.phone,
        address=row.address,
        common_maturity_date=row.common_maturity_date if hasattr(row, "common_maturity_date") else None,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


# ── Public API ─────────────────────────────────────────────────────────────────

def create(session: Session, data: dict) -> Borrower:
    """
    Insert a new borrower record.

    Required keys in data: borrower_name
    Optional keys: email, phone, address, managed_by

    Returns the newly created Borrower.
    """
    result = session.execute(
        text("""
            INSERT INTO borrowers (borrower_name, email, phone, address, managed_by, portfolio_interest_rate, portfolio_interest_rate_frequency)
            VALUES (:borrower_name, :email, :phone, :address, :managed_by, NULL, NULL)
        """),
        {
            "borrower_name": data["borrower_name"],
            "email": data.get("email"),
            "phone": data.get("phone"),
            "address": data.get("address"),
            "managed_by": data.get("managed_by"),
        },
    )
    new_id = result.lastrowid
    return get_by_id(session, new_id)


def get_by_id(session: Session, borrower_id: int) -> Optional[Borrower]:
    """Fetch a single borrower by primary key."""
    row = session.execute(
        text("SELECT * FROM borrowers WHERE borrower_id = :borrower_id"),
        {"borrower_id": borrower_id},
    ).fetchone()
    return _row_to_borrower(row) if row else None


def update(session: Session, borrower_id: int, data: dict) -> Borrower:
    """
    Update a borrower record with provided fields.

    Only updates fields present in data dict.
    Returns the updated Borrower.
    """
    allowed_fields = {"borrower_name", "email", "phone", "address"}
    safe_fields = {k: v for k, v in data.items() if k in allowed_fields}

    if not safe_fields:
        return get_by_id(session, borrower_id)

    set_clauses = [f"{col} = :{col}" for col in safe_fields]
    set_clauses.append("updated_at = CURRENT_TIMESTAMP")
    set_sql = ", ".join(set_clauses)

    params = {**safe_fields, "borrower_id": borrower_id}
    session.execute(
        text(f"UPDATE borrowers SET {set_sql} WHERE borrower_id = :borrower_id"),
        params,
    )
    return get_by_id(session, borrower_id)


def delete_cascade(session: Session, borrower_id: int) -> None:
    """
    Hard-delete a borrower and ALL associated records from the database.

    Deletes from: loan_notes (via loan_ids), loans, portfolio_events,
    portfolio_payments, accrual_ledger, portfolio_amortization, borrowers.

    Does NOT commit — the caller owns the transaction.
    """
    # Get all loan_ids for this borrower (needed for loan_notes cleanup)
    loan_rows = session.execute(
        text("SELECT loan_id FROM loans WHERE borrower_id = :bid"),
        {"bid": borrower_id},
    ).fetchall()
    loan_ids = [r.loan_id for r in loan_rows]

    # Delete loan_notes for all loans belonging to this borrower
    if loan_ids:
        for lid in loan_ids:
            session.execute(
                text("DELETE FROM loan_notes WHERE loan_id = :lid"),
                {"lid": lid},
            )

    # Delete loans
    session.execute(
        text("DELETE FROM loans WHERE borrower_id = :bid"),
        {"bid": borrower_id},
    )

    # Delete portfolio_events
    session.execute(
        text("DELETE FROM portfolio_events WHERE borrower_id = :bid"),
        {"bid": borrower_id},
    )

    # Delete portfolio_payments
    session.execute(
        text("DELETE FROM portfolio_payments WHERE borrower_id = :bid"),
        {"bid": borrower_id},
    )

    # Delete accrual_ledger
    session.execute(
        text("DELETE FROM accrual_ledger WHERE borrower_id = :bid"),
        {"bid": borrower_id},
    )

    # Delete portfolio_amortization
    session.execute(
        text("DELETE FROM portfolio_amortization WHERE borrower_id = :bid"),
        {"bid": borrower_id},
    )

    # Delete the borrower record itself
    session.execute(
        text("DELETE FROM borrowers WHERE borrower_id = :bid"),
        {"bid": borrower_id},
    )


def search(session: Session, query: str, limit: int = 20) -> list:
    """
    Search borrowers by name (case-insensitive LIKE).

    Returns list of Borrower objects matching the query.
    """
    rows = session.execute(
        text("""
            SELECT * FROM borrowers
            WHERE borrower_name LIKE :query
            ORDER BY borrower_name ASC
            LIMIT :limit
        """),
        {"query": f"%{query}%", "limit": limit},
    ).fetchall()
    return [_row_to_borrower(r) for r in rows]


def list_all(session: Session, page: int = 1, page_size: int = 25) -> PagedResult:
    """
    Return a paginated list of all borrowers.
    """
    total = session.execute(
        text("SELECT COUNT(*) FROM borrowers")
    ).scalar() or 0

    offset = (page - 1) * page_size
    rows = session.execute(
        text("""
            SELECT * FROM borrowers
            ORDER BY borrower_name ASC
            LIMIT :limit OFFSET :offset
        """),
        {"limit": page_size, "offset": offset},
    ).fetchall()

    items = [_row_to_borrower(r) for r in rows]
    total_pages = math.ceil(total / page_size) if page_size > 0 else 0

    return PagedResult(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_portfolio_stats(session: Session, borrower_id: int) -> dict:
    """
    Compute portfolio statistics for a borrower from their linked loans.

    Returns dict with:
        total_principal, active_loan_count, current_rate,
        current_rate_frequency, loan_start_date, loan_end_date
    """
    row = session.execute(
        text("""
            SELECT
                COALESCE(SUM(principal), 0) AS total_principal,
                COUNT(CASE WHEN status IN ('Active', 'Approved', 'Pending') THEN 1 END) AS active_loan_count,
                MIN(start_date) AS loan_start_date,
                MAX(maturity_date) AS loan_end_date
            FROM loans
            WHERE borrower_id = :borrower_id AND is_deleted = FALSE
        """),
        {"borrower_id": borrower_id},
    ).fetchone()

    # Get the most recent loan's interest rate
    rate_row = session.execute(
        text("""
            SELECT interest_rate, interest_rate_frequency
            FROM loans
            WHERE borrower_id = :borrower_id AND is_deleted = FALSE
            ORDER BY created_at DESC
            LIMIT 1
        """),
        {"borrower_id": borrower_id},
    ).fetchone()

    return {
        "total_principal": float(row.total_principal) if row else 0,
        "active_loan_count": int(row.active_loan_count) if row else 0,
        "loan_start_date": row.loan_start_date if row else None,
        "loan_end_date": row.loan_end_date if row else None,
        "current_rate": float(rate_row.interest_rate) if rate_row else None,
        "current_rate_frequency": rate_row.interest_rate_frequency if rate_row else None,
    }


def get_loans_for_borrower(session: Session, borrower_id: int) -> list:
    """
    Get all non-deleted loans for a borrower.

    Returns list of loan row dicts.
    """
    rows = session.execute(
        text("""
            SELECT * FROM loans
            WHERE borrower_id = :borrower_id AND is_deleted = FALSE
            ORDER BY created_at DESC
        """),
        {"borrower_id": borrower_id},
    ).fetchall()
    return rows


def list_portfolios(session: Session, page: int = 1, page_size: int = 25, search_query: str = None, managed_by: int = None) -> PagedResult:
    """
    Return a paginated list of borrower portfolios with computed stats.

    Each entry includes: borrower info + total_principal, active_loan_count,
    current rate, start/end dates.

    If managed_by is provided, only returns borrowers owned by that manager.
    """
    where_parts = []
    params = {"limit": page_size, "offset": (page - 1) * page_size}

    if search_query:
        where_parts.append("b.borrower_name LIKE :search")
        params["search"] = f"%{search_query}%"

    if managed_by is not None:
        where_parts.append("b.managed_by = :managed_by")
        params["managed_by"] = managed_by

    where_clause = ("WHERE " + " AND ".join(where_parts)) if where_parts else ""

    # Count
    count_sql = f"SELECT COUNT(*) FROM borrowers b {where_clause}"
    total = session.execute(text(count_sql), params).scalar() or 0

    # Data query with portfolio stats via subqueries
    data_sql = text(f"""
        SELECT
            b.borrower_id,
            b.borrower_name,
            b.email,
            b.phone,
            b.address,
            b.created_at,
            b.updated_at,
            COALESCE((SELECT SUM(l.principal) FROM loans l WHERE l.borrower_id = b.borrower_id AND l.is_deleted = FALSE), 0) AS total_principal,
            COALESCE((SELECT COUNT(*) FROM loans l WHERE l.borrower_id = b.borrower_id AND l.is_deleted = FALSE AND l.status IN ('Active', 'Approved', 'Pending')), 0) AS active_loan_count,
            (SELECT l.interest_rate FROM loans l WHERE l.borrower_id = b.borrower_id AND l.is_deleted = FALSE ORDER BY l.created_at DESC LIMIT 1) AS current_rate,
            (SELECT l.interest_rate_frequency FROM loans l WHERE l.borrower_id = b.borrower_id AND l.is_deleted = FALSE ORDER BY l.created_at DESC LIMIT 1) AS current_rate_frequency,
            (SELECT MIN(l.start_date) FROM loans l WHERE l.borrower_id = b.borrower_id AND l.is_deleted = FALSE) AS loan_start_date,
            (SELECT MAX(l.maturity_date) FROM loans l WHERE l.borrower_id = b.borrower_id AND l.is_deleted = FALSE) AS loan_end_date
        FROM borrowers b
        {where_clause}
        ORDER BY b.borrower_name ASC
        LIMIT :limit OFFSET :offset
    """)

    rows = session.execute(data_sql, params).fetchall()
    items = []
    for r in rows:
        items.append(BorrowerPortfolio(
            borrower_id=r.borrower_id,
            borrower_name=r.borrower_name,
            email=r.email,
            phone=r.phone,
            address=r.address,
            total_principal=float(r.total_principal) if r.total_principal else 0,
            active_loan_count=int(r.active_loan_count) if r.active_loan_count else 0,
            current_rate=float(r.current_rate) if r.current_rate else None,
            current_rate_frequency=r.current_rate_frequency,
            loan_start_date=r.loan_start_date,
            loan_end_date=r.loan_end_date,
            future_value=0,  # Calculated in service layer
            created_at=r.created_at,
            updated_at=r.updated_at,
        ))

    total_pages = math.ceil(total / page_size) if page_size > 0 else 0

    return PagedResult(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def update_common_maturity_date(session: Session, borrower_id: int, maturity_date: Optional[date]) -> None:
    """
    Update the common_maturity_date for a borrower.

    Sets the field to the given date, or NULL if maturity_date is None
    (e.g. when all active loans are deleted).
    """
    session.execute(
        text("""
            UPDATE borrowers
            SET common_maturity_date = :maturity_date,
                updated_at = CURRENT_TIMESTAMP
            WHERE borrower_id = :borrower_id
        """),
        {"borrower_id": borrower_id, "maturity_date": maturity_date},
    )


def get_common_maturity_date(session: Session, borrower_id: int) -> Optional[date]:
    """
    Retrieve the common_maturity_date for a borrower.

    Returns the date value, or None if not set or borrower not found.
    """
    row = session.execute(
        text("SELECT common_maturity_date FROM borrowers WHERE borrower_id = :borrower_id"),
        {"borrower_id": borrower_id},
    ).fetchone()
    if row is None:
        return None
    return row.common_maturity_date


def get_latest_rate(session: Session, borrower_id: int) -> Optional[dict]:
    """
    Retrieve the interest_rate and interest_rate_frequency from the most
    recently created non-deleted loan for a borrower.

    Returns a dict with 'interest_rate' and 'interest_rate_frequency',
    or None if no non-deleted loans exist.
    """
    row = session.execute(
        text("""
            SELECT interest_rate, interest_rate_frequency
            FROM loans
            WHERE borrower_id = :borrower_id AND is_deleted = FALSE
            ORDER BY created_at DESC
            LIMIT 1
        """),
        {"borrower_id": borrower_id},
    ).fetchone()

    if row is None:
        return None

    return {
        "interest_rate": float(row.interest_rate),
        "interest_rate_frequency": row.interest_rate_frequency,
    }


# ── Portfolio field helpers ────────────────────────────────────────────────────

# Allowed portfolio-level columns that can be read/written via portfolio helpers.
_PORTFOLIO_FIELDS = frozenset([
    "portfolio_interest_rate",
    "portfolio_interest_rate_frequency",
    "portfolio_start_date",
    "portfolio_end_date",
    "portfolio_status",
    "outstanding_principal",
])


def update_portfolio_fields(session: Session, borrower_id: int, fields_dict: dict) -> None:
    """
    Update one or more portfolio-level fields on a borrower record.

    Only keys present in *fields_dict* that match the allowed portfolio field
    names are persisted. Unknown keys are silently ignored.

    Parameters
    ----------
    session : Session
        Active SQLAlchemy session (caller manages commit/rollback).
    borrower_id : int
        Target borrower/portfolio primary key.
    fields_dict : dict
        Mapping of portfolio field names to new values.
    """
    safe_fields = {k: v for k, v in fields_dict.items() if k in _PORTFOLIO_FIELDS}

    if not safe_fields:
        return

    set_clauses = [f"{col} = :{col}" for col in safe_fields]
    set_clauses.append("updated_at = CURRENT_TIMESTAMP")
    set_sql = ", ".join(set_clauses)

    params = {**safe_fields, "borrower_id": borrower_id}
    session.execute(
        text(f"UPDATE borrowers SET {set_sql} WHERE borrower_id = :borrower_id"),
        params,
    )


def get_portfolio_state(session: Session, borrower_id: int) -> Optional[dict]:
    """
    Retrieve all portfolio-level fields for a borrower.

    Returns a dict containing borrower_id plus all portfolio columns, or
    None if the borrower does not exist.

    Keys returned:
        borrower_id, portfolio_interest_rate, portfolio_start_date,
        portfolio_end_date, portfolio_status, outstanding_principal
    """
    row = session.execute(
        text("""
            SELECT
                borrower_id,
                portfolio_interest_rate,
                portfolio_interest_rate_frequency,
                portfolio_start_date,
                portfolio_end_date,
                portfolio_status,
                outstanding_principal
            FROM borrowers
            WHERE borrower_id = :borrower_id
        """),
        {"borrower_id": borrower_id},
    ).fetchone()

    if row is None:
        return None

    return {
        "borrower_id": row.borrower_id,
        "portfolio_interest_rate": float(row.portfolio_interest_rate) if row.portfolio_interest_rate is not None else None,
        "portfolio_interest_rate_frequency": row.portfolio_interest_rate_frequency if row.portfolio_interest_rate_frequency else None,
        "portfolio_start_date": row.portfolio_start_date,
        "portfolio_end_date": row.portfolio_end_date,
        "portfolio_status": row.portfolio_status,
        "outstanding_principal": float(row.outstanding_principal) if row.outstanding_principal is not None else None,
    }
