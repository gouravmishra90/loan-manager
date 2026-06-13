"""
Loan repository for the Loan Management System.

All queries use parameterized SQLAlchemy text() — no string interpolation.
Callers are responsible for session commit/rollback.
"""

import math
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session


# ── Dataclasses ────────────────────────────────────────────────────────────────

@dataclass
class Loan:
    loan_id: int
    portfolio_manager_id: int
    borrower_id: Optional[int]
    borrower_name: str
    borrower_email: Optional[str]
    borrower_phone: Optional[str]
    borrower_address: Optional[str]
    principal: float
    interest_rate: float
    interest_rate_frequency: str
    loan_term_months: int
    start_date: Any          # date | str (SQLite may return str)
    maturity_date: Any        # date | str
    current_balance: float
    status: str
    next_payment_date: Optional[Any]
    last_payment_date: Optional[Any]
    notes: Optional[str]
    is_deleted: bool
    created_at: Any           # datetime | str
    updated_at: Any           # datetime | str


@dataclass
class PagedResult:
    items: list
    total: int
    page: int
    page_size: int
    total_pages: int


# ── Column allowlists ──────────────────────────────────────────────────────────

# Maps user-supplied sort_by strings to SQL-safe column identifiers.
# Only columns in this dict are accepted; anything else falls back to loan_id.
_SORT_COLUMN_ALLOWLIST: dict[str, str] = {
    "loan_id":           "loan_id",
    "borrower_name":     "borrower_name",
    "principal":         "principal",
    "interest_rate":     "interest_rate",
    "current_balance":   "current_balance",
    "status":            "status",
    "next_payment_date": "next_payment_date",
}

# Columns that may be updated via update().
_UPDATABLE_FIELDS: frozenset[str] = frozenset([
    "borrower_name",
    "borrower_email",
    "borrower_phone",
    "borrower_address",
    "principal",
    "interest_rate",
    "interest_rate_frequency",
    "loan_term_months",
    "start_date",
    "maturity_date",
    "notes",
    "status",
    "current_balance",
    "next_payment_date",
    "last_payment_date",
])


# ── Internal helpers ───────────────────────────────────────────────────────────

def _row_to_loan(row) -> Loan:
    """Map a SQLAlchemy Row to a Loan dataclass."""
    return Loan(
        loan_id=row.loan_id,
        portfolio_manager_id=row.portfolio_manager_id,
        borrower_id=getattr(row, 'borrower_id', None),
        borrower_name=row.borrower_name,
        borrower_email=row.borrower_email,
        borrower_phone=row.borrower_phone,
        borrower_address=row.borrower_address,
        principal=float(row.principal),
        interest_rate=float(row.interest_rate),
        interest_rate_frequency=getattr(row, 'interest_rate_frequency', 'ANNUAL') or 'ANNUAL',
        loan_term_months=int(row.loan_term_months),
        start_date=row.start_date,
        maturity_date=row.maturity_date,
        current_balance=float(row.current_balance),
        status=row.status,
        next_payment_date=row.next_payment_date,
        last_payment_date=row.last_payment_date,
        notes=row.notes,
        is_deleted=bool(row.is_deleted),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


# ── Public API ─────────────────────────────────────────────────────────────────

def list_loans(
    session: Session,
    manager_id: int,
    role: str,
    filters: Optional[dict] = None,
    page: int = 1,
    page_size: int = 20,
    sort_by: str = "loan_id",
    sort_dir: str = "asc",
) -> PagedResult:
    """
    Return a paginated list of non-deleted loans.

    Args:
        session:    Active SQLAlchemy session.
        manager_id: ID of the requesting user (used when role is PORTFOLIO_MANAGER).
        role:       User role — "PORTFOLIO_MANAGER" restricts results to that manager.
        filters:    Optional dict with keys:
                        "status" (str)  — exact match on status column
                        "search" (str)  — LIKE filter on borrower_name
        page:       1-based page number.
        page_size:  Number of rows per page.
        sort_by:    Column name to sort by (validated against allowlist).
        sort_dir:   "asc" or "desc".

    Returns:
        PagedResult with matching Loan items and pagination metadata.
    """
    if filters is None:
        filters = {}

    # Validate / sanitise sort parameters using the allowlist — never interpolate
    # user input directly into SQL.
    safe_sort_col = _SORT_COLUMN_ALLOWLIST.get(sort_by, "loan_id")
    safe_sort_dir = "DESC" if sort_dir.lower() == "desc" else "ASC"

    # Build WHERE clause fragments and bind-parameter dict dynamically.
    where_clauses = ["is_deleted = FALSE"]
    params: dict[str, Any] = {}

    if role == "PORTFOLIO_MANAGER":
        where_clauses.append("portfolio_manager_id = :manager_id")
        params["manager_id"] = manager_id

    if filters.get("status"):
        where_clauses.append("status = :status")
        params["status"] = filters["status"]

    if filters.get("search"):
        where_clauses.append("borrower_name LIKE :search")
        params["search"] = f"%{filters['search']}%"

    where_sql = " AND ".join(where_clauses)

    # Count query — reuse same WHERE clause and params.
    count_sql = text(f"SELECT COUNT(*) FROM loans WHERE {where_sql}")  # noqa: S608
    total: int = session.execute(count_sql, params).scalar() or 0

    # Data query — ORDER BY and LIMIT/OFFSET use allowlisted, not user-supplied values.
    offset = (page - 1) * page_size
    data_params = {**params, "limit": page_size, "offset": offset}
    data_sql = text(
        f"SELECT * FROM loans WHERE {where_sql} "  # noqa: S608
        f"ORDER BY {safe_sort_col} {safe_sort_dir} "
        f"LIMIT :limit OFFSET :offset"
    )
    rows = session.execute(data_sql, data_params).fetchall()

    items = [_row_to_loan(r) for r in rows]
    total_pages = math.ceil(total / page_size) if page_size > 0 else 0

    return PagedResult(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


def get_by_id(session: Session, loan_id: int) -> Optional[Loan]:
    """
    Fetch a single non-deleted loan by primary key.

    Returns None if the loan does not exist or has been soft-deleted.
    """
    row = session.execute(
        text(
            "SELECT * FROM loans WHERE loan_id = :loan_id AND is_deleted = FALSE"
        ),
        {"loan_id": loan_id},
    ).fetchone()
    return _row_to_loan(row) if row else None


def insert(session: Session, loan_data: dict) -> Loan:
    """
    Insert a new loan row.

    The caller must supply all required fields including maturity_date and
    current_balance.  Does NOT commit.

    Returns the newly created Loan (re-fetched by lastrowid / last_insert_rowid).
    """
    # Convert Decimal values to float for SQLite compatibility
    safe_data = {
        k: float(v) if isinstance(v, Decimal) else v
        for k, v in loan_data.items()
    }

    result = session.execute(
        text("""
            INSERT INTO loans (
                portfolio_manager_id,
                borrower_id,
                borrower_name,
                borrower_email,
                borrower_phone,
                borrower_address,
                principal,
                interest_rate,
                interest_rate_frequency,
                loan_term_months,
                start_date,
                maturity_date,
                current_balance,
                status,
                next_payment_date,
                last_payment_date,
                notes
            ) VALUES (
                :portfolio_manager_id,
                :borrower_id,
                :borrower_name,
                :borrower_email,
                :borrower_phone,
                :borrower_address,
                :principal,
                :interest_rate,
                :interest_rate_frequency,
                :loan_term_months,
                :start_date,
                :maturity_date,
                :current_balance,
                :status,
                :next_payment_date,
                :last_payment_date,
                :notes
            )
        """),
        safe_data,
    )

    new_id = result.lastrowid
    loan = get_by_id(session, new_id)
    if loan is None:
        raise RuntimeError(f"Failed to retrieve newly inserted loan (id={new_id})")
    return loan


def update(session: Session, loan_id: int, fields: dict) -> Loan:
    """
    Update whitelisted fields on an existing loan.

    Only keys present in *fields* that are also in the updatable allowlist are
    written.  ``updated_at`` is always set to CURRENT_TIMESTAMP.  Does NOT commit.

    Returns the updated Loan.

    Raises:
        ValueError: if *fields* contains no recognised updatable keys.
        RuntimeError: if the loan cannot be re-fetched after the update.
    """
    # Filter to only allowlisted fields to prevent arbitrary column injection.
    safe_fields = {k: v for k, v in fields.items() if k in _UPDATABLE_FIELDS}

    if not safe_fields:
        raise ValueError(
            "No updatable fields provided. Allowed fields: "
            + ", ".join(sorted(_UPDATABLE_FIELDS))
        )

    # Build SET clause from safe field names (these come from the allowlist,
    # not from user input, so interpolation is safe here).
    set_clauses = [f"{col} = :{col}" for col in safe_fields]
    set_clauses.append("updated_at = CURRENT_TIMESTAMP")
    set_sql = ", ".join(set_clauses)

    # Convert Decimal values to float for SQLite compatibility
    params = {
        k: float(v) if isinstance(v, Decimal) else v
        for k, v in safe_fields.items()
    }
    params["loan_id"] = loan_id

    session.execute(
        text(f"UPDATE loans SET {set_sql} WHERE loan_id = :loan_id"),  # noqa: S608
        params,
    )

    loan = get_by_id(session, loan_id)
    if loan is None:
        raise RuntimeError(f"Loan id={loan_id} not found after update")
    return loan


def soft_delete(session: Session, loan_id: int) -> None:
    """
    Mark a loan as deleted by setting is_deleted = TRUE.

    Does NOT commit.
    """
    session.execute(
        text("UPDATE loans SET is_deleted = TRUE WHERE loan_id = :loan_id"),
        {"loan_id": loan_id},
    )
