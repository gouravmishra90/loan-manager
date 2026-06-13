"""
Report service — portfolio statistics and export generation.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.data_access import loan_repo
from backend.utils import export_utils


# ── Default export columns ────────────────────────────────────────────────────

DEFAULT_EXPORT_COLUMNS = [
    "loan_id",
    "borrower_name",
    "principal",
    "interest_rate",
    "current_balance",
    "status",
    "start_date",
    "maturity_date",
]


# ── DTOs ──────────────────────────────────────────────────────────────────────

@dataclass
class PortfolioStats:
    total_portfolio_value: float
    average_interest_rate: float
    active_loan_count: int
    delinquent_loan_count: int
    total_payments_this_period: float
    total_loan_count: int


# ── Public API ────────────────────────────────────────────────────────────────


def portfolio_stats(session: Session, user_id: int, role: str) -> PortfolioStats:
    """Compute aggregate portfolio statistics."""
    # Build WHERE clause for role scoping
    where = "is_deleted = FALSE"
    params: dict = {}
    if role == "PORTFOLIO_MANAGER":
        where += " AND portfolio_manager_id = :user_id"
        params["user_id"] = user_id

    # Total portfolio value (Active + Delinquent)
    row = session.execute(
        text(f"SELECT COALESCE(SUM(current_balance), 0) as total "
             f"FROM loans WHERE {where} AND status IN ('Active', 'Delinquent')"),
        params,
    ).fetchone()
    total_portfolio_value = float(row.total)

    # Average interest rate
    row = session.execute(
        text(f"SELECT COALESCE(AVG(interest_rate), 0) as avg_rate, COUNT(*) as cnt "
             f"FROM loans WHERE {where}"),
        params,
    ).fetchone()
    average_interest_rate = float(row.avg_rate)
    total_loan_count = int(row.cnt)

    # Active count
    row = session.execute(
        text(f"SELECT COUNT(*) as cnt FROM loans WHERE {where} AND status = 'Active'"),
        params,
    ).fetchone()
    active_loan_count = int(row.cnt)

    # Delinquent count
    row = session.execute(
        text(f"SELECT COUNT(*) as cnt FROM loans WHERE {where} AND status = 'Delinquent'"),
        params,
    ).fetchone()
    delinquent_loan_count = int(row.cnt)

    # Total payments this month
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    payment_params: dict = {"month_start": month_start.isoformat()}
    if role == "PORTFOLIO_MANAGER":
        payment_sql = text(
            "SELECT COALESCE(SUM(p.amount), 0) as total "
            "FROM payments p JOIN loans l ON p.loan_id = l.loan_id "
            "WHERE l.portfolio_manager_id = :user_id AND l.is_deleted = FALSE "
            "AND p.recorded_at >= :month_start"
        )
        payment_params["user_id"] = user_id
    else:
        payment_sql = text(
            "SELECT COALESCE(SUM(p.amount), 0) as total "
            "FROM payments p JOIN loans l ON p.loan_id = l.loan_id "
            "WHERE l.is_deleted = FALSE AND p.recorded_at >= :month_start"
        )
    row = session.execute(payment_sql, payment_params).fetchone()
    total_payments_this_period = float(row.total)

    return PortfolioStats(
        total_portfolio_value=total_portfolio_value,
        average_interest_rate=round(average_interest_rate, 4),
        active_loan_count=active_loan_count,
        delinquent_loan_count=delinquent_loan_count,
        total_payments_this_period=total_payments_this_period,
        total_loan_count=total_loan_count,
    )


def _fetch_loans_for_export(
    session: Session, user_id: int, role: str, loan_ids: Optional[List[int]]
) -> List[dict]:
    """Fetch loans as list of dicts for export."""
    if loan_ids:
        # Fetch specific loans by ID
        loans = []
        for lid in loan_ids:
            loan = loan_repo.get_by_id(session, lid)
            if loan is not None:
                # Verify ownership for PORTFOLIO_MANAGER
                if role == "PORTFOLIO_MANAGER" and loan.portfolio_manager_id != user_id:
                    continue
                loans.append(loan)
    else:
        result = loan_repo.list_loans(
            session, manager_id=user_id, role=role, page=1, page_size=10000
        )
        loans = result.items

    # Convert to dicts
    return [
        {
            "loan_id": l.loan_id,
            "borrower_name": l.borrower_name,
            "borrower_email": l.borrower_email or "",
            "borrower_phone": l.borrower_phone or "",
            "principal": l.principal,
            "interest_rate": l.interest_rate,
            "loan_term_months": l.loan_term_months,
            "current_balance": l.current_balance,
            "status": l.status,
            "start_date": str(l.start_date),
            "maturity_date": str(l.maturity_date),
            "next_payment_date": str(l.next_payment_date) if l.next_payment_date else "",
            "last_payment_date": str(l.last_payment_date) if l.last_payment_date else "",
            "notes": l.notes or "",
        }
        for l in loans
    ]


def export_csv(
    session: Session,
    user_id: int,
    role: str,
    loan_ids: Optional[List[int]] = None,
    columns: Optional[List[str]] = None,
) -> bytes:
    """Export loans as CSV bytes."""
    rows = _fetch_loans_for_export(session, user_id, role, loan_ids)
    cols = columns or DEFAULT_EXPORT_COLUMNS
    return export_utils.to_csv(rows, cols)


def export_xlsx(
    session: Session,
    user_id: int,
    role: str,
    loan_ids: Optional[List[int]] = None,
    columns: Optional[List[str]] = None,
) -> bytes:
    """Export loans as Excel (.xlsx) bytes."""
    rows = _fetch_loans_for_export(session, user_id, role, loan_ids)
    cols = columns or DEFAULT_EXPORT_COLUMNS
    return export_utils.to_xlsx(rows, cols)
