"""
Loan route handlers.

Mounted at /api/v1/loans by app.py.
"""

from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.api_server.middleware import require_auth
from backend.business_logic import loan_service
from backend.business_logic.loan_service import CreateLoanDTO, EditLoanDTO
from backend.data_access.db import get_db
from backend.data_access.loan_repo import Loan
from backend.data_access.user_repo import User

router = APIRouter()


# ── Pydantic request bodies ───────────────────────────────────────────────────


class CreateLoanRequest(BaseModel):
    borrower_name: str
    principal: Decimal
    interest_rate: Decimal
    loan_term_months: int
    start_date: date
    end_date: Optional[date] = None
    borrower_id: Optional[int] = None
    interest_rate_frequency: str = "ANNUAL"
    borrower_email: Optional[str] = None
    borrower_phone: Optional[str] = None
    borrower_address: Optional[str] = None
    notes: Optional[str] = None


class EditLoanRequest(BaseModel):
    borrower_name: Optional[str] = None
    borrower_email: Optional[str] = None
    borrower_phone: Optional[str] = None
    borrower_address: Optional[str] = None
    principal: Optional[Decimal] = None
    interest_rate: Optional[Decimal] = None
    interest_rate_frequency: Optional[str] = None
    loan_term_months: Optional[int] = None
    start_date: Optional[date] = None
    notes: Optional[str] = None


class ChangeStatusRequest(BaseModel):
    status: str


# ── Helpers ────────────────────────────────────────────────────────────────────


def _loan_to_dict(loan: Loan) -> dict:
    """Convert a Loan dataclass to a JSON-serialisable dict."""
    data = loan.__dict__.copy()
    # Convert date/datetime objects to ISO strings for JSON
    for key, value in data.items():
        if isinstance(value, (date,)):
            data[key] = value.isoformat() if value else None
    return data


# ── Endpoints ──────────────────────────────────────────────────────────────────


@router.get("/")
def list_loans(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    status: Optional[str] = Query(None),
    sort_by: str = Query("loan_id"),
    sort_dir: str = Query("asc"),
    search: Optional[str] = Query(None),
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """List loans with pagination, filtering, and sorting."""
    filters = {}
    if status:
        filters["status"] = status
    if search:
        filters["search"] = search

    result = loan_service.list_loans(
        session,
        user_id=current_user.user_id,
        role=current_user.role,
        filters=filters if filters else None,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )

    return {
        "success": True,
        "data": {
            "items": [_loan_to_dict(loan) for loan in result.items],
            "total": result.total,
            "page": result.page,
            "page_size": result.page_size,
            "total_pages": result.total_pages,
        },
    }


@router.post("/", status_code=201)
def create_loan(
    body: CreateLoanRequest,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Create a new loan."""
    dto = CreateLoanDTO(
        borrower_name=body.borrower_name,
        principal=body.principal,
        interest_rate=body.interest_rate,
        loan_term_months=body.loan_term_months,
        start_date=body.start_date,
        end_date=body.end_date,
        borrower_id=body.borrower_id,
        interest_rate_frequency=body.interest_rate_frequency,
        borrower_email=body.borrower_email,
        borrower_phone=body.borrower_phone,
        borrower_address=body.borrower_address,
        notes=body.notes,
    )

    loan = loan_service.create_loan(session, current_user.user_id, dto)
    session.commit()

    return {"success": True, "data": _loan_to_dict(loan)}


@router.get("/{loan_id}")
def get_loan(
    loan_id: int,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Get a single loan by ID."""
    loan = loan_service.get_loan(session, loan_id, current_user.user_id, current_user.role)
    return {"success": True, "data": _loan_to_dict(loan)}


@router.patch("/{loan_id}")
def edit_loan(
    loan_id: int,
    body: EditLoanRequest,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Edit an existing loan (partial update)."""
    dto = EditLoanDTO(
        borrower_name=body.borrower_name,
        borrower_email=body.borrower_email,
        borrower_phone=body.borrower_phone,
        borrower_address=body.borrower_address,
        principal=body.principal,
        interest_rate=body.interest_rate,
        interest_rate_frequency=body.interest_rate_frequency,
        loan_term_months=body.loan_term_months,
        start_date=body.start_date,
        notes=body.notes,
    )

    updated_loan = loan_service.edit_loan(
        session, loan_id, current_user.user_id, current_user.role, dto
    )
    session.commit()

    return {"success": True, "data": _loan_to_dict(updated_loan)}


@router.delete("/{loan_id}")
def delete_loan(
    loan_id: int,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Soft-delete a loan with portfolio recalculation (Admin only).

    Validates ADMIN role, capitalizes outstanding interest, soft-deletes the loan,
    and returns recalculated portfolio metrics for the affected borrower.
    Requirements: 3.1, 3.2, 3.5, 3.6
    """
    metrics = loan_service.delete_loan_with_recalculation(
        session, loan_id, current_user.user_id, current_user.role
    )
    session.commit()

    # Convert PortfolioMetrics dataclass to JSON-serialisable dict
    metrics_data = {
        "future_value": float(metrics.future_value),
        "total_principal": float(metrics.total_principal),
        "active_loan_count": metrics.active_loan_count,
        "weighted_rate": float(metrics.weighted_rate),
        "maturity_date_range": (
            [d.isoformat() for d in metrics.maturity_date_range]
            if metrics.maturity_date_range
            else None
        ),
    }

    return {"success": True, "data": metrics_data}


@router.get("/{loan_id}/amortization")
def get_amortization_schedule(loan_id: int):
    """Deprecated: Use GET /api/v1/borrowers/{portfolio_id}/amortization instead."""
    return JSONResponse(
        status_code=410,
        content={
            "code": "DEPRECATED_ENDPOINT",
            "message": "This endpoint is deprecated. Use GET /api/v1/borrowers/{portfolio_id}/amortization for portfolio-level amortization."
        }
    )


@router.post("/{loan_id}/status")
def change_loan_status(
    loan_id: int,
    body: ChangeStatusRequest,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Change the status of a loan."""
    updated_loan = loan_service.change_status(
        session, loan_id, current_user.user_id, current_user.role, body.status
    )
    session.commit()

    return {"success": True, "data": _loan_to_dict(updated_loan)}
