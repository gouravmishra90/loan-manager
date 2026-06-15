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
    total_investment: float
    average_interest_rate: float
    active_loan_count: int
    delinquent_loan_count: int
    total_payments_this_period: float
    total_loan_count: int


# ── Public API ────────────────────────────────────────────────────────────────


def portfolio_stats(session: Session, user_id: int, role: str) -> PortfolioStats:
    """Compute aggregate portfolio statistics."""
    # Build WHERE clause for borrower scoping (via managed_by)
    borrower_where = ""
    borrower_params: dict = {}
    if role == "PORTFOLIO_MANAGER":
        borrower_where = "WHERE managed_by = :user_id"
        borrower_params["user_id"] = user_id

    # Build WHERE clause for loan scoping (for active_loan_count)
    loan_where = "l.is_deleted = FALSE"
    loan_params: dict = {}
    if role == "PORTFOLIO_MANAGER":
        loan_where += " AND b.managed_by = :user_id"
        loan_params["user_id"] = user_id

    # Total portfolio value = sum of current_value across managed borrowers,
    # using the same projection engine as the individual borrower page.
    from backend.business_logic.portfolio_service import get_dashboard_portfolios
    dashboard = get_dashboard_portfolios(session, managed_by=user_id if role == "PORTFOLIO_MANAGER" else None)
    total_portfolio_value = float(dashboard["total_current_value"])

    # Total investment = sum of total_principal across managed borrowers
    # For ADMIN: all borrowers; For PORTFOLIO_MANAGER: only their borrowers
    investment_sql = f"""
        SELECT COALESCE(SUM(
            COALESCE((SELECT SUM(l.principal) FROM loans l WHERE l.borrower_id = b.borrower_id AND l.is_deleted = FALSE), 0)
        ), 0) AS total_investment
        FROM borrowers b
        {borrower_where}
    """
    row = session.execute(text(investment_sql), borrower_params).fetchone()
    total_investment = float(row.total_investment) if row else 0.0

    # Average interest rate (from loans, scoped via borrower)
    row = session.execute(
        text(f"""
            SELECT COALESCE(AVG(l.interest_rate), 0) as avg_rate, COUNT(l.loan_id) as cnt
            FROM loans l
            JOIN borrowers b ON l.borrower_id = b.borrower_id
            WHERE {loan_where}
        """),
        loan_params,
    ).fetchone()
    average_interest_rate = float(row.avg_rate)
    total_loan_count = int(row.cnt)

    # Active loan count (scoped via borrower)
    row = session.execute(
        text(f"""
            SELECT COUNT(l.loan_id) as cnt
            FROM loans l
            JOIN borrowers b ON l.borrower_id = b.borrower_id
            WHERE {loan_where} AND l.status = 'Active'
        """),
        loan_params,
    ).fetchone()
    active_loan_count = int(row.cnt)

    # Delinquent count (scoped via borrower)
    row = session.execute(
        text(f"""
            SELECT COUNT(l.loan_id) as cnt
            FROM loans l
            JOIN borrowers b ON l.borrower_id = b.borrower_id
            WHERE {loan_where} AND l.status = 'Delinquent'
        """),
        loan_params,
    ).fetchone()
    delinquent_loan_count = int(row.cnt)

    # Total payments this month (scoped via borrower)
    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    payment_params: dict = {"month_start": month_start.isoformat()}
    if role == "PORTFOLIO_MANAGER":
        payment_sql = text(
            "SELECT COALESCE(SUM(p.amount), 0) as total "
            "FROM payments p "
            "JOIN loans l ON p.loan_id = l.loan_id "
            "JOIN borrowers b ON l.borrower_id = b.borrower_id "
            "WHERE b.managed_by = :user_id AND l.is_deleted = FALSE "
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
        total_investment=total_investment,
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
