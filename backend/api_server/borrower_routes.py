"""
Borrower route handlers.

Mounted at /api/v1/borrowers by app.py.
Provides borrower portfolio management and search endpoints.
"""

import io
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.api_server.middleware import require_auth, require_admin
from backend.business_logic import borrower_service
from backend.business_logic.borrower_service import CreateBorrowerDTO
from backend.business_logic.portfolio_calc_engine import (
    AccrualPeriod,
    LoanSummary,
    ProjectionPeriodRow,
    generate_monthly_projection,
    generate_period_projection,
)
from backend.business_logic.portfolio_service import (
    get_portfolio_amortization,
    get_portfolio_detail,
    get_dashboard_portfolios,
    update_portfolio_metadata,
    PortfolioMetadataDTO,
)
from backend.data_access import accrual_ledger_repo, borrower_repo, portfolio_event_repo
from backend.data_access.db import get_db
from backend.data_access.user_repo import User
from backend.utils import export_utils

router = APIRouter()


# ── Pydantic request bodies ───────────────────────────────────────────────────


class CreateBorrowerRequest(BaseModel):
    borrower_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None


class PortfolioMetadataRequest(BaseModel):
    borrower_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    interest_rate: Optional[Decimal] = None
    interest_rate_frequency: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


# ── Helpers ────────────────────────────────────────────────────────────────────


def _borrower_to_dict(borrower) -> dict:
    """Convert a Borrower dataclass to a JSON-serialisable dict."""
    return {
        "borrower_id": borrower.borrower_id,
        "borrower_name": borrower.borrower_name,
        "email": borrower.email,
        "phone": borrower.phone,
        "address": borrower.address,
        "created_at": str(borrower.created_at) if borrower.created_at else None,
        "updated_at": str(borrower.updated_at) if borrower.updated_at else None,
    }


def _portfolio_to_dict(portfolio) -> dict:
    """Convert a BorrowerPortfolio to a JSON-serialisable dict."""
    return {
        "borrower_id": portfolio.borrower_id,
        "borrower_name": portfolio.borrower_name,
        "email": portfolio.email,
        "phone": portfolio.phone,
        "address": portfolio.address,
        "total_principal": portfolio.total_principal,
        "active_loan_count": portfolio.active_loan_count,
        "current_rate": portfolio.current_rate,
        "current_rate_frequency": portfolio.current_rate_frequency,
        "loan_start_date": str(portfolio.loan_start_date) if portfolio.loan_start_date else None,
        "loan_end_date": str(portfolio.loan_end_date) if portfolio.loan_end_date else None,
        "future_value": portfolio.future_value,
        "created_at": str(portfolio.created_at) if portfolio.created_at else None,
        "updated_at": str(portfolio.updated_at) if portfolio.updated_at else None,
    }


# ── Endpoints ──────────────────────────────────────────────────────────────────


@router.get("/")
def list_borrower_portfolios(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    search: Optional[str] = Query(None),
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """List all borrower portfolios with computed statistics, Future Value, and Current Value."""
    # Scope to manager's own borrowers for PORTFOLIO_MANAGER; ADMIN sees all
    managed_by = current_user.user_id if current_user.role == "PORTFOLIO_MANAGER" else None

    result = borrower_service.list_borrower_portfolios(
        session,
        page=page,
        page_size=page_size,
        search_query=search,
        managed_by=managed_by,
    )

    # Get dashboard data with current_value per portfolio (scoped to same manager)
    dashboard = get_dashboard_portfolios(session, managed_by=managed_by)

    # Build a lookup of current_value by borrower_id
    current_value_map = {
        p["borrower_id"]: p["current_value"]
        for p in dashboard["portfolios"]
    }

    # Augment each portfolio item with current_value
    items = []
    for p in result.items:
        d = _portfolio_to_dict(p)
        cv = current_value_map.get(p.borrower_id)
        d["current_value"] = float(cv) if cv is not None else None
        items.append(d)

    return {
        "success": True,
        "data": {
            "items": items,
            "total": result.total,
            "page": result.page,
            "page_size": result.page_size,
            "total_pages": result.total_pages,
            "total_current_value": float(dashboard["total_current_value"]),
        },
    }


@router.get("/search")
def search_borrowers(
    q: str = Query("", min_length=0),
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Search borrowers by name (for autocomplete/dropdown)."""
    borrowers = borrower_service.search_borrowers(session, q)
    return {
        "success": True,
        "data": [_borrower_to_dict(b) for b in borrowers],
    }


@router.get("/{borrower_id}/latest-rate")
def get_latest_rate(
    borrower_id: int,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Get latest interest rate for a borrower (for auto-population)."""
    from backend.data_access import borrower_repo
    from backend.utils.error_codes import NOT_FOUND

    # Verify borrower exists
    borrower = borrower_repo.get_by_id(session, borrower_id)
    if not borrower:
        raise HTTPException(status_code=404, detail=NOT_FOUND)

    result = borrower_service.get_latest_rate_for_borrower(session, borrower_id)
    if result is None:
        return {"success": True, "data": {}}

    return {
        "success": True,
        "data": {
            "interest_rate": result["interest_rate"],
            "interest_rate_frequency": result["interest_rate_frequency"],
        },
    }


@router.delete("/{borrower_id}")
def delete_borrower(
    borrower_id: int,
    current_user: User = Depends(require_admin),
    session: Session = Depends(get_db),
):
    """
    Permanently delete a borrower and ALL associated records.

    Requires ADMIN role. Removes the borrower, all their loans, loan notes,
    portfolio events, portfolio payments, accrual ledger entries, and
    portfolio amortization records.

    Returns 404 if borrower does not exist.
    """
    from backend.utils.error_codes import NOT_FOUND, error_response

    borrower = borrower_repo.get_by_id(session, borrower_id)
    if not borrower:
        raise HTTPException(
            status_code=404,
            detail=error_response(NOT_FOUND, f"Borrower with ID {borrower_id} not found"),
        )

    borrower_repo.delete_cascade(session, borrower_id)
    session.commit()

    return {
        "success": True,
        "message": f"Borrower '{borrower.borrower_name}' and all associated records have been permanently deleted.",
    }


@router.get("/{borrower_id}")
def get_borrower_portfolio(
    borrower_id: int,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Get detailed borrower portfolio including loans, Future Value, and Current Value."""
    portfolio = borrower_service.get_portfolio_with_fv(session, borrower_id)

    # Compute Future Value using the Monthly Projection Report logic
    # (projection to portfolio_end_date)
    portfolio_end_date = None
    portfolio_state = borrower_repo.get_portfolio_state(session, borrower_id)
    if portfolio_state and portfolio_state.get("portfolio_end_date"):
        mat = portfolio_state["portfolio_end_date"]
        portfolio_end_date = date.fromisoformat(mat) if isinstance(mat, str) else mat
    if portfolio_end_date is None:
        portfolio_end_date = borrower_repo.get_common_maturity_date(session, borrower_id)
    if portfolio_end_date is None and portfolio.get("loan_end_date"):
        end_dt = portfolio["loan_end_date"]
        portfolio_end_date = date.fromisoformat(str(end_dt)) if isinstance(end_dt, str) else end_dt

    if portfolio_end_date:
        fv = _compute_projection_value(borrower_id, session, portfolio_end_date)
        if fv is not None:
            portfolio["future_value"] = float(fv)

    # Compute Current Value using the same projection logic but with today as end date
    today = date.today()
    cv = _compute_projection_value(borrower_id, session, today)
    if cv is not None:
        portfolio["current_value"] = float(cv)
    else:
        portfolio["current_value"] = None

    # Get associated loans
    from backend.data_access import loan_repo
    from backend.api_server.loan_routes import _loan_to_dict

    loans_rows = borrower_repo.get_loans_for_borrower(session, borrower_id)
    # Convert loan rows to dicts using loan_repo helper
    loans_data = []
    for row in loans_rows:
        loan = loan_repo._row_to_loan(row)
        loans_data.append(_loan_to_dict(loan))

    # Assign sequential event_display_id based on chronological order (earliest = 1)
    sorted_loans = sorted(loans_data, key=lambda l: (l.get("start_date") or "", l.get("loan_id", 0)))
    for idx, loan_dict in enumerate(sorted_loans, start=1):
        loan_dict["event_display_id"] = idx

    portfolio["loans"] = loans_data

    # Fetch latest note for each loan
    from sqlalchemy import text as sa_text
    for loan_dict in loans_data:
        note_row = session.execute(
            sa_text("""
                SELECT note_text FROM loan_notes
                WHERE loan_id = :lid
                ORDER BY created_at DESC LIMIT 1
            """),
            {"lid": loan_dict["loan_id"]},
        ).fetchone()
        loan_dict["latest_note"] = note_row.note_text if note_row else None

    return {
        "success": True,
        "data": portfolio,
    }


@router.get("/{borrower_id}/amortization")
def get_portfolio_amortization_endpoint(
    borrower_id: int,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Get the portfolio-level amortization schedule for a borrower."""
    schedule_entries = get_portfolio_amortization(session, borrower_id)
    return {
        "success": True,
        "data": schedule_entries,
    }


@router.post("/", status_code=201)
def create_borrower(
    body: CreateBorrowerRequest,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Create a new borrower record."""
    dto = CreateBorrowerDTO(
        borrower_name=body.borrower_name,
        email=body.email,
        phone=body.phone,
        address=body.address,
    )

    borrower = borrower_service.create_borrower(session, dto)
    session.commit()

    return {"success": True, "data": _borrower_to_dict(borrower)}


@router.patch("/{borrower_id}/metadata")
def patch_portfolio_metadata(
    borrower_id: int,
    body: PortfolioMetadataRequest,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Update portfolio metadata fields; returns regenerated amortization when financial fields change."""
    from backend.utils.error_codes import AUTHZ_FORBIDDEN, VALIDATION_ERROR

    payload = PortfolioMetadataDTO(
        borrower_name=body.borrower_name,
        email=body.email,
        phone=body.phone,
        address=body.address,
        interest_rate=body.interest_rate,
        interest_rate_frequency=body.interest_rate_frequency,
        start_date=body.start_date,
        end_date=body.end_date,
    )

    try:
        result = update_portfolio_metadata(
            session, borrower_id, current_user.user_id, current_user.role, payload
        )
    except PermissionError:
        raise HTTPException(
            status_code=403,
            detail={"code": AUTHZ_FORBIDDEN, "message": "Insufficient permissions"},
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": VALIDATION_ERROR, "message": str(exc)},
        )

    session.commit()

    return {"success": True, "data": result}


# ── Monthly Projection Helpers ─────────────────────────────────────────────────

# Column keys matching ProjectionPeriodRow fields for export
_MONTHLY_PROJECTION_COLUMNS = [
    "period_start",
    "period_end",
    "opening_balance",
    "principal_change",
    "balance_after_event",
    "days",
    "interest_accrued",
    "closing_balance",
    "event_type",
]

# Human-readable column headers for display
_MONTHLY_PROJECTION_HEADERS = [
    "Start Date",
    "End Date",
    "Opening Balance",
    "Principal Change",
    "Balance After Event",
    "Days",
    "Interest Accrued",
    "Closing Balance",
    "Event Type",
]


def _timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")


def _compute_projection_value(borrower_id: int, session: Session, end_date) -> Optional[Decimal]:
    """
    Compute the projected portfolio value at a given end_date using the same
    period projection logic as the Monthly Projection Report.

    Returns the closing_balance of the last projection period, or None if
    projection cannot be generated (no loans, no dates, etc.).
    """
    from sqlalchemy import text as sa_text

    borrower = borrower_repo.get_by_id(session, borrower_id)
    if not borrower:
        return None

    loan_rows = borrower_repo.get_loans_for_borrower(session, borrower_id)
    if not loan_rows:
        return None

    # Get portfolio state for authoritative metadata values
    portfolio_state = borrower_repo.get_portfolio_state(session, borrower_id)

    # Determine effective annual rate: prefer portfolio-level rate
    effective_annual_rate = None
    rate_frequency = "ANNUAL"
    if portfolio_state and portfolio_state.get("portfolio_interest_rate") is not None:
        effective_annual_rate = Decimal(str(portfolio_state["portfolio_interest_rate"]))
        rate_frequency = portfolio_state.get("portfolio_interest_rate_frequency", "ANNUAL") or "ANNUAL"
    else:
        total_principal = sum(Decimal(str(row.principal)) for row in loan_rows if not row.is_deleted)
        if total_principal > Decimal("0"):
            effective_annual_rate = sum(
                Decimal(str(row.principal)) * Decimal(str(row.interest_rate))
                for row in loan_rows if not row.is_deleted
            ) / total_principal
            # Determine rate frequency from the most recent loan
            most_recent_loan = max(
                (row for row in loan_rows if not row.is_deleted),
                key=lambda r: r.created_at if r.created_at else '',
                default=None,
            )
            if most_recent_loan and most_recent_loan.interest_rate_frequency:
                rate_frequency = most_recent_loan.interest_rate_frequency
        else:
            effective_annual_rate = Decimal("0")

    # Convert monthly rate to annual if needed
    if rate_frequency == "MONTHLY" and effective_annual_rate:
        effective_annual_rate = effective_annual_rate * Decimal("12")

    # Convert end_date
    if isinstance(end_date, str):
        end_date = date.fromisoformat(end_date)

    # Convert loan rows to LoanSummary objects
    loans = []
    for row in loan_rows:
        if row.is_deleted:
            continue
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

    if not loans:
        return None

    # Fetch portfolio events (excluding events tied to soft-deleted loans)
    events = portfolio_event_repo.list_active_events(session, borrower_id)

    # Also fetch portfolio payments and include them as REPAYMENT events
    payment_rows = session.execute(
        sa_text("SELECT payment_date, amount FROM portfolio_payments WHERE borrower_id = :bid AND (is_deleted = 0 OR is_deleted IS NULL) ORDER BY payment_date"),
        {"bid": borrower_id},
    ).fetchall()

    all_events = list(events)
    for pr in payment_rows:
        pd = pr.payment_date
        if isinstance(pd, str):
            pd = date.fromisoformat(pd)
        all_events.append({
            "event_type": "REPAYMENT",
            "event_date": pd,
            "amount": pr.amount,
        })

    # Generate period projection
    period_rows = generate_period_projection(
        borrower_id=borrower_id,
        loans=loans,
        portfolio_end_date=end_date,
        effective_annual_rate=effective_annual_rate,
        portfolio_events=all_events if all_events else None,
    )

    if not period_rows:
        return None

    return period_rows[-1].closing_balance


def _build_projection_rows(borrower_id: int, session: Session) -> list:
    """
    Generate period-level projection rows for a borrower.

    Uses portfolio-level metadata (interest rate, frequency, start/end dates)
    as the authoritative source for calculations.

    Each row represents a period bounded by either calendar month boundaries
    or event dates (DISBURSEMENT, REMOVAL, REPAYMENT). Interest is calculated
    uniformly using daily compounding for the exact number of days in each period.

    Returns a list of dicts suitable for JSON or export.
    Raises HTTPException on validation failure.
    """
    from backend.utils.error_codes import NOT_FOUND, VALIDATION_ERROR, error_response
    from sqlalchemy import text as sa_text

    # Validate borrower exists
    borrower = borrower_repo.get_by_id(session, borrower_id)
    if not borrower:
        raise HTTPException(
            status_code=404,
            detail=error_response(NOT_FOUND, f"Borrower with ID {borrower_id} not found"),
        )

    # Get active loans for borrower
    loan_rows = borrower_repo.get_loans_for_borrower(session, borrower_id)
    if not loan_rows:
        raise HTTPException(
            status_code=400,
            detail=error_response(
                VALIDATION_ERROR,
                "Cannot generate report: no active loans exist for this borrower",
            ),
        )

    # Get portfolio state for authoritative metadata values
    portfolio_state = borrower_repo.get_portfolio_state(session, borrower_id)

    # Determine portfolio_end_date: prefer portfolio_end_date, fall back to common_maturity_date, then loan max
    portfolio_end_date = None
    if portfolio_state and portfolio_state.get("portfolio_end_date"):
        mat = portfolio_state["portfolio_end_date"]
        if isinstance(mat, str):
            portfolio_end_date = date.fromisoformat(mat)
        else:
            portfolio_end_date = mat

    if portfolio_end_date is None:
        portfolio_end_date = borrower_repo.get_common_maturity_date(session, borrower_id)

    if portfolio_end_date is None:
        maturity_dates = []
        for row in loan_rows:
            mat = row.maturity_date
            if mat is not None:
                if isinstance(mat, str):
                    mat = date.fromisoformat(mat)
                maturity_dates.append(mat)
        if maturity_dates:
            portfolio_end_date = max(maturity_dates)
        else:
            raise HTTPException(
                status_code=400,
                detail=error_response(
                    VALIDATION_ERROR,
                    "Cannot generate report: no end date defined for this borrower's portfolio",
                ),
            )

    if isinstance(portfolio_end_date, str):
        portfolio_end_date = date.fromisoformat(portfolio_end_date)

    # Determine effective annual rate: prefer portfolio-level rate
    effective_annual_rate = None
    rate_frequency = "ANNUAL"
    if portfolio_state and portfolio_state.get("portfolio_interest_rate") is not None:
        effective_annual_rate = Decimal(str(portfolio_state["portfolio_interest_rate"]))
        rate_frequency = portfolio_state.get("portfolio_interest_rate_frequency", "ANNUAL") or "ANNUAL"
    else:
        # Fallback: weighted average from loans
        total_principal = sum(Decimal(str(row.principal)) for row in loan_rows if not row.is_deleted)
        if total_principal > Decimal("0"):
            effective_annual_rate = sum(
                Decimal(str(row.principal)) * Decimal(str(row.interest_rate))
                for row in loan_rows if not row.is_deleted
            ) / total_principal
            # Determine rate frequency from the most recent loan
            most_recent_loan = max(
                (row for row in loan_rows if not row.is_deleted),
                key=lambda r: r.created_at if r.created_at else '',
                default=None,
            )
            if most_recent_loan and most_recent_loan.interest_rate_frequency:
                rate_frequency = most_recent_loan.interest_rate_frequency
        else:
            effective_annual_rate = Decimal("0")

    # Convert monthly rate to annual if needed
    if rate_frequency == "MONTHLY" and effective_annual_rate:
        effective_annual_rate = effective_annual_rate * Decimal("12")

    # Convert loan rows to LoanSummary objects
    loans: list = []
    for row in loan_rows:
        if row.is_deleted:
            continue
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

    # Fetch portfolio events (excluding events tied to soft-deleted loans)
    events = portfolio_event_repo.list_active_events(session, borrower_id)

    # Also fetch portfolio payments and include them as REPAYMENT events
    payment_rows = session.execute(
        sa_text("SELECT payment_date, amount FROM portfolio_payments WHERE borrower_id = :bid AND (is_deleted = 0 OR is_deleted IS NULL) ORDER BY payment_date"),
        {"bid": borrower_id},
    ).fetchall()

    # Convert portfolio payments to event format and merge with events
    all_events = list(events)  # copy
    for pr in payment_rows:
        pd = pr.payment_date
        if isinstance(pd, str):
            pd = date.fromisoformat(pd)
        all_events.append({
            "event_type": "REPAYMENT",
            "event_date": pd,
            "amount": pr.amount,
        })

    # Generate the period-level projection using the engine
    period_rows = generate_period_projection(
        borrower_id=borrower_id,
        loans=loans,
        portfolio_end_date=portfolio_end_date,
        effective_annual_rate=effective_annual_rate,
        portfolio_events=all_events if all_events else None,
    )

    # Serialize to JSON-friendly format
    result = []
    for row in period_rows:
        result.append({
            "period_start": row.period_start.isoformat(),
            "period_end": row.period_end.isoformat(),
            "opening_balance": float(row.opening_balance),
            "principal_change": float(row.principal_change),
            "balance_after_event": float(row.balance_after_event),
            "days": row.days,
            "interest_accrued": float(row.interest_accrued),
            "closing_balance": float(row.closing_balance),
            "event_type": row.event_type or "-",
        })

    return result


def _generate_projection_pdf(rows: list) -> bytes:
    """
    Generate a PDF document from period projection rows using fpdf2.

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
    col_widths = [28, 28, 30, 28, 32, 15, 28, 30, 30]

    for i, header in enumerate(_MONTHLY_PROJECTION_HEADERS):
        pdf.cell(col_widths[i], 8, header, border=1, align="C")
    pdf.ln()

    # Table rows
    pdf.set_font("Helvetica", "", 7)
    for row in rows:
        values = [row.get(col, "") for col in _MONTHLY_PROJECTION_COLUMNS]
        for i, value in enumerate(values):
            # Format dates to DD/MM/YYYY for display
            cell_val = str(value)
            if i in (0, 1) and isinstance(value, str) and len(value) == 10 and '-' in value:
                parts = value.split('-')
                cell_val = f"{parts[2]}/{parts[1]}/{parts[0]}"
            pdf.cell(col_widths[i], 7, cell_val, border=1, align="C")
        pdf.ln()

    return pdf.output()


# ── Monthly Projection Endpoints ──────────────────────────────────────────────


@router.get("/{borrower_id}/monthly-projection")
def get_monthly_projection(
    borrower_id: int,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """
    Generate a monthly projection report for a borrower's portfolio.

    Returns JSON with monthly rows containing opening/closing balances,
    principal changes, interest accrued/capitalized, projected future value,
    and portfolio maturity date.
    """
    rows = _build_projection_rows(borrower_id, session)
    return {"success": True, "data": rows}


@router.get("/{borrower_id}/monthly-projection/export/xlsx")
def export_monthly_projection_xlsx(
    borrower_id: int,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """
    Export monthly projection report as an Excel (.xlsx) file.

    Returns a downloadable .xlsx file with the full monthly projection data.
    """
    rows = _build_projection_rows(borrower_id, session)

    xlsx_bytes = export_utils.to_xlsx(rows, _MONTHLY_PROJECTION_COLUMNS)

    filename = f"monthly_projection_{borrower_id}_{_timestamp()}.xlsx"
    return StreamingResponse(
        io.BytesIO(xlsx_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/{borrower_id}/monthly-projection/export/pdf")
def export_monthly_projection_pdf(
    borrower_id: int,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """
    Export monthly projection report as a PDF file.

    Returns a downloadable PDF with the full monthly projection data
    formatted as a table.
    """
    rows = _build_projection_rows(borrower_id, session)

    pdf_bytes = _generate_projection_pdf(rows)

    filename = f"monthly_projection_{borrower_id}_{_timestamp()}.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
