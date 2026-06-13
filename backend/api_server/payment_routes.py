"""
Payment route handlers.

Mounted at /api/v1/loans by app.py (endpoints are nested under /{loan_id}/payments).
"""

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.api_server.middleware import require_auth
from backend.business_logic import payment_service
from backend.business_logic.loan_service import get_loan
from backend.business_logic.payment_service import RecordPaymentDTO
from backend.data_access import payment_repo
from backend.data_access.db import get_db
from backend.data_access.user_repo import User

router = APIRouter()


class PaymentRequest(BaseModel):
    amount: float
    payment_date: date
    payment_method: str


def _payment_to_dict(payment) -> dict:
    return {
        "payment_id": payment.payment_id,
        "loan_id": payment.loan_id,
        "recorded_by": payment.recorded_by,
        "amount": str(payment.amount),
        "principal_applied": str(payment.principal_applied),
        "interest_applied": str(payment.interest_applied),
        "payment_date": str(payment.payment_date),
        "payment_method": payment.payment_method,
        "receipt_number": payment.receipt_number,
        "recorded_at": str(payment.recorded_at),
    }


@router.get("/{loan_id}/payments")
def list_payments(
    loan_id: int,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """List all payments for a loan."""
    # Verify access
    get_loan(session, loan_id, current_user.user_id, current_user.role)
    payments = payment_repo.list_by_loan(session, loan_id)
    return {"success": True, "data": {"items": [_payment_to_dict(p) for p in payments]}}


@router.post("/{loan_id}/payments", status_code=201)
def record_payment(
    loan_id: int,
    body: PaymentRequest,
    request: Request,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Record a new payment against a loan."""
    dto = RecordPaymentDTO(
        amount=Decimal(str(body.amount)),
        payment_date=body.payment_date,
        payment_method=body.payment_method,
    )
    ip = request.client.host if request.client else None
    payment = payment_service.record_payment(
        session, loan_id, current_user.user_id, current_user.role, dto, ip_address=ip
    )
    session.commit()
    return {"success": True, "data": _payment_to_dict(payment)}


@router.get("/{loan_id}/payments/{payment_id}")
def get_payment(
    loan_id: int,
    payment_id: int,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Get a single payment receipt."""
    # Verify loan access
    get_loan(session, loan_id, current_user.user_id, current_user.role)
    payment = payment_repo.get_by_id(session, payment_id)
    if payment is None or payment.loan_id != loan_id:
        raise HTTPException(status_code=404, detail="Payment not found")
    return {"success": True, "data": _payment_to_dict(payment)}
