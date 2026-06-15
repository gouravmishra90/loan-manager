"""
Report route handlers.

Mounted at /api/v1/reports by app.py.
"""

import io
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from backend.api_server.middleware import require_auth, require_portfolio_manager
from backend.business_logic import report_service
from backend.business_logic.portfolio_calc_engine import (
    AccrualPeriod,
    LoanSummary,
    MonthlyRow,
    generate_monthly_projection,
)
from backend.data_access import accrual_ledger_repo, borrower_repo
from backend.data_access.db import get_db
from backend.data_access.user_repo import User
from backend.utils import error_codes, export_utils

router = APIRouter()


def _parse_loan_ids(loan_ids_str: Optional[str]) -> Optional[list]:
    """Parse comma-separated loan IDs string to list of ints."""
    if not loan_ids_str:
        return None
    try:
        return [int(x.strip()) for x in loan_ids_str.split(",") if x.strip()]
    except ValueError:
        return None


def _parse_columns(columns_str: Optional[str]) -> Optional[list]:
    """Parse comma-separated columns string to list."""
    if not columns_str:
        return None
    return [c.strip() for c in columns_str.split(",") if c.strip()]


def _timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")


@router.get("/portfolio")
def get_portfolio_stats(
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Return aggregate portfolio statistics."""
    stats = report_service.portfolio_stats(session, current_user.user_id, current_user.role)
    return {
        "success": True,
        "data": {
            "total_portfolio_value": stats.total_portfolio_value,
            "total_investment": stats.total_investment,
            "average_interest_rate": stats.average_interest_rate,
            "active_loan_count": stats.active_loan_count,
            "delinquent_loan_count": stats.delinquent_loan_count,
            "total_payments_this_period": stats.total_payments_this_period,
            "total_loan_count": stats.total_loan_count,
        },
    }


@router.get("/export/csv")
def export_csv(
    loan_ids: Optional[str] = Query(None),
    columns: Optional[str] = Query(None),
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Export loans as CSV file download."""
    parsed_ids = _parse_loan_ids(loan_ids)
    parsed_cols = _parse_columns(columns)

    csv_bytes = report_service.export_csv(
        session, current_user.user_id, current_user.role, parsed_ids, parsed_cols
    )

    filename = f"loans_export_{_timestamp()}.csv"
    return StreamingResponse(
        io.BytesIO(csv_bytes),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/export/xlsx")
def export_xlsx(
    loan_ids: Optional[str] = Query(None),
    columns: Optional[str] = Query(None),
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Export loans as Excel (.xlsx) file download."""
    parsed_ids = _parse_loan_ids(loan_ids)
    parsed_cols = _parse_columns(columns)

    xlsx_bytes = report_service.export_xlsx(
        session, current_user.user_id, current_user.role, parsed_ids, parsed_cols
    )

    filename = f"loans_export_{_timestamp()}.xlsx"
    return StreamingResponse(
        io.BytesIO(xlsx_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )



@router.get("/borrower/{borrower_id}/monthly-projection")
def get_monthly_projection(
    borrower_id: int,
    current_user: User = Depends(require_portfolio_manager),
    session: Session = Depends(get_db),
):
    """
    Generate a monthly projection report for a borrower's portfolio.

    Requires PORTFOLIO_MANAGER role.
    Returns 404 if borrower not found, 400 if borrower has no active loans.
    """
    # Validate borrower exists
    borrower = borrower_repo.get_by_id(session, borrower_id)
    if not borrower:
        raise HTTPException(
            status_code=404,
            detail=error_codes.error_response(
                error_codes.NOT_FOUND,
                f"Borrower with ID {borrower_id} not found",
            ),
        )

    # Get active loans for borrower
    loan_rows = borrower_repo.get_loans_for_borrower(session, borrower_id)
    if not loan_rows:
        raise HTTPException(
            status_code=400,
            detail=error_codes.error_response(
                error_codes.VALIDATION_ERROR,
                "Cannot generate report: no active loans exist for this borrower",
            ),
        )

    # Get common maturity date
    common_maturity_date = borrower_repo.get_common_maturity_date(session, borrower_id)
    if common_maturity_date is None:
        # Fallback: use the latest maturity_date from active loans
        maturity_dates = []
        for row in loan_rows:
            mat = row.maturity_date
            if mat is not None:
                if isinstance(mat, str):
                    mat = date.fromisoformat(mat)
                maturity_dates.append(mat)
        if maturity_dates:
            common_maturity_date = max(maturity_dates)
        else:
            raise HTTPException(
                status_code=400,
                detail=error_codes.error_response(
                    error_codes.VALIDATION_ERROR,
                    "Cannot generate report: no maturity date defined for this borrower's loans",
                ),
            )
    elif isinstance(common_maturity_date, str):
        common_maturity_date = date.fromisoformat(common_maturity_date)

    # Convert loan rows to LoanSummary objects
    loans: list = []
    for row in loan_rows:
        start = row.start_date
        if isinstance(start, str):
            start = date.fromisoformat(start)
        maturity = row.maturity_date
        if isinstance(maturity, str):
            maturity = date.fromisoformat(maturity)
        created = row.created_at
        if isinstance(created, str):
            created = date.fromisoformat(created[:10])  # Extract date portion
        elif hasattr(created, "date"):
            created = created.date() if callable(getattr(created, "date")) else created

        loans.append(LoanSummary(
            loan_id=row.loan_id,
            principal=Decimal(str(row.principal)),
            start_date=start,
            maturity_date=maturity,
            interest_rate=Decimal(str(row.interest_rate)),
            created_at=created,
        ))

    # Compute effective annual rate (principal-weighted average)
    total_principal = sum(loan.principal for loan in loans)
    if total_principal > Decimal("0"):
        effective_annual_rate = sum(
            loan.principal * loan.interest_rate for loan in loans
        ) / total_principal
    else:
        effective_annual_rate = Decimal("0")

    # Get accrual ledger and convert to AccrualPeriod objects
    ledger_rows = accrual_ledger_repo.get_ledger(session, borrower_id)
    accrual_ledger: list = []
    for row in ledger_rows:
        start_dt = row.period_start_date
        if isinstance(start_dt, str):
            start_dt = date.fromisoformat(start_dt)
        end_dt = row.period_end_date
        if isinstance(end_dt, str):
            end_dt = date.fromisoformat(end_dt)

        accrual_ledger.append(AccrualPeriod(
            start_date=start_dt,
            end_date=end_dt,
            opening_principal=row.opening_principal,
            daily_rate=row.daily_rate,
            days=row.days_in_period,
            accrued_interest=row.accrued_interest,
            capitalized_amount=row.capitalized_amount,
            closing_principal=row.closing_principal,
        ))

    # Generate the monthly projection
    current_date = date.today()
    rows = generate_monthly_projection(
        borrower_id=borrower_id,
        accrual_ledger=accrual_ledger,
        loans=loans,
        common_maturity_date=common_maturity_date,
        current_date=current_date,
        effective_annual_rate=effective_annual_rate,
    )

    # Serialize to JSON-friendly format
    result = []
    for row in rows:
        result.append({
            "month_year": row.month_year,
            "opening_balance": str(row.opening_balance),
            "principal_added": str(row.principal_added),
            "principal_removed": str(row.principal_removed),
            "interest_accrued": str(row.interest_accrued),
            "interest_capitalized": str(row.interest_capitalized),
            "closing_balance": str(row.closing_balance),
            "projected_future_value": str(row.projected_future_value),
            "portfolio_maturity_date": row.portfolio_maturity_date.isoformat(),
        })

    return {"success": True, "data": result}


# ── Monthly Projection Export Helpers ─────────────────────────────────────────

# Column keys matching MonthlyRow fields for export
_MONTHLY_PROJECTION_COLUMNS = [
    "month_year",
    "opening_balance",
    "principal_added",
    "principal_removed",
    "interest_accrued",
    "interest_capitalized",
    "closing_balance",
    "projected_future_value",
    "portfolio_maturity_date",
]

# Human-readable column headers for display
_MONTHLY_PROJECTION_HEADERS = [
    "Month/Year",
    "Opening Balance",
    "Principal Added",
    "Principal Removed",
    "Interest Accrued",
    "Interest Capitalized",
    "Closing Balance",
    "Projected Future Value",
    "Portfolio Maturity Date",
]


def _generate_projection_data(
    borrower_id: int, session: Session
) -> list:
    """
    Generate monthly projection rows for a borrower.

    Returns a list of dicts suitable for export (same logic as the JSON endpoint).
    Raises HTTPException on validation failure.
    """
    # Validate borrower exists
    borrower = borrower_repo.get_by_id(session, borrower_id)
    if not borrower:
        raise HTTPException(
            status_code=404,
            detail=error_codes.error_response(
                error_codes.NOT_FOUND,
                f"Borrower with ID {borrower_id} not found",
            ),
        )

    # Get active loans for borrower
    loan_rows = borrower_repo.get_loans_for_borrower(session, borrower_id)
    if not loan_rows:
        raise HTTPException(
            status_code=400,
            detail=error_codes.error_response(
                error_codes.VALIDATION_ERROR,
                "Cannot generate report: no active loans exist for this borrower",
            ),
        )

    # Get common maturity date
    common_maturity_date = borrower_repo.get_common_maturity_date(session, borrower_id)
    if common_maturity_date is None:
        maturity_dates = []
        for row in loan_rows:
            mat = row.maturity_date
            if mat is not None:
                if isinstance(mat, str):
                    mat = date.fromisoformat(mat)
                maturity_dates.append(mat)
        if maturity_dates:
            common_maturity_date = max(maturity_dates)
        else:
            raise HTTPException(
                status_code=400,
                detail=error_codes.error_response(
                    error_codes.VALIDATION_ERROR,
                    "Cannot generate report: no maturity date defined for this borrower's loans",
                ),
            )
    elif isinstance(common_maturity_date, str):
        common_maturity_date = date.fromisoformat(common_maturity_date)

    # Convert loan rows to LoanSummary objects
    loans: list = []
    for row in loan_rows:
        start = row.start_date
        if isinstance(start, str):
            start = date.fromisoformat(start)
        maturity = row.maturity_date
        if isinstance(maturity, str):
            maturity = date.fromisoformat(maturity)
        created = row.created_at
        if isinstance(created, str):
            created = date.fromisoformat(created[:10])
        elif hasattr(created, "date"):
            created = created.date() if callable(getattr(created, "date")) else created

        loans.append(LoanSummary(
            loan_id=row.loan_id,
            principal=Decimal(str(row.principal)),
            start_date=start,
            maturity_date=maturity,
            interest_rate=Decimal(str(row.interest_rate)),
            created_at=created,
        ))

    # Compute effective annual rate (principal-weighted average)
    total_principal = sum(loan.principal for loan in loans)
    if total_principal > Decimal("0"):
        effective_annual_rate = sum(
            loan.principal * loan.interest_rate for loan in loans
        ) / total_principal
    else:
        effective_annual_rate = Decimal("0")

    # Get accrual ledger
    ledger_rows = accrual_ledger_repo.get_ledger(session, borrower_id)
    accrual_ledger: list = []
    for row in ledger_rows:
        start_dt = row.period_start_date
        if isinstance(start_dt, str):
            start_dt = date.fromisoformat(start_dt)
        end_dt = row.period_end_date
        if isinstance(end_dt, str):
            end_dt = date.fromisoformat(end_dt)

        accrual_ledger.append(AccrualPeriod(
            start_date=start_dt,
            end_date=end_dt,
            opening_principal=row.opening_principal,
            daily_rate=row.daily_rate,
            days=row.days_in_period,
            accrued_interest=row.accrued_interest,
            capitalized_amount=row.capitalized_amount,
            closing_principal=row.closing_principal,
        ))

    # Generate projection
    current_date = date.today()
    rows = generate_monthly_projection(
        borrower_id=borrower_id,
        accrual_ledger=accrual_ledger,
        loans=loans,
        common_maturity_date=common_maturity_date,
        current_date=current_date,
        effective_annual_rate=effective_annual_rate,
    )

    # Convert to list of dicts for export utilities
    result = []
    for row in rows:
        result.append({
            "month_year": row.month_year,
            "opening_balance": str(row.opening_balance),
            "principal_added": str(row.principal_added),
            "principal_removed": str(row.principal_removed),
            "interest_accrued": str(row.interest_accrued),
            "interest_capitalized": str(row.interest_capitalized),
            "closing_balance": str(row.closing_balance),
            "projected_future_value": str(row.projected_future_value),
            "portfolio_maturity_date": row.portfolio_maturity_date.isoformat(),
        })

    return result


def _generate_projection_pdf(rows: list) -> bytes:
    """
    Generate a PDF document from monthly projection rows using fpdf2.

    Returns bytes of the PDF file content.
    """
    from fpdf import FPDF

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Title
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, "Monthly Projection Report", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.ln(5)

    # Table header
    pdf.set_font("Helvetica", "B", 7)
    col_widths = [22, 30, 28, 28, 28, 30, 30, 35, 35]  # Total ~266mm (landscape A4 usable ~277mm)

    for i, header in enumerate(_MONTHLY_PROJECTION_HEADERS):
        pdf.cell(col_widths[i], 8, header, border=1, align="C")
    pdf.ln()

    # Table rows
    pdf.set_font("Helvetica", "", 7)
    for row in rows:
        values = [row.get(col, "") for col in _MONTHLY_PROJECTION_COLUMNS]
        for i, value in enumerate(values):
            pdf.cell(col_widths[i], 7, str(value), border=1, align="C")
        pdf.ln()

    return pdf.output()


# ── Export Endpoints ──────────────────────────────────────────────────────────


@router.get("/borrower/{borrower_id}/monthly-projection/export/xlsx")
def export_monthly_projection_xlsx(
    borrower_id: int,
    current_user: User = Depends(require_portfolio_manager),
    session: Session = Depends(get_db),
):
    """
    Export monthly projection report as an Excel (.xlsx) file.

    Requires PORTFOLIO_MANAGER role.
    Returns 404 if borrower not found, 400 if borrower has no active loans.
    """
    rows = _generate_projection_data(borrower_id, session)

    xlsx_bytes = export_utils.to_xlsx(rows, _MONTHLY_PROJECTION_COLUMNS)

    filename = f"monthly_projection_{borrower_id}_{_timestamp()}.xlsx"
    return StreamingResponse(
        io.BytesIO(xlsx_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/borrower/{borrower_id}/monthly-projection/export/pdf")
def export_monthly_projection_pdf(
    borrower_id: int,
    current_user: User = Depends(require_portfolio_manager),
    session: Session = Depends(get_db),
):
    """
    Export monthly projection report as a PDF file.

    Requires PORTFOLIO_MANAGER role.
    Returns 404 if borrower not found, 400 if borrower has no active loans.
    """
    rows = _generate_projection_data(borrower_id, session)

    pdf_bytes = _generate_projection_pdf(rows)

    filename = f"monthly_projection_{borrower_id}_{_timestamp()}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
