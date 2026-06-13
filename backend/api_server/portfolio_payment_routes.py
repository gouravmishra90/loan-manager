"""
Portfolio Payment API routes.
Payments are recorded at the borrower portfolio level (not individual loans).
"""
import uuid
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.data_access.db import get_db
from backend.api_server.middleware import require_auth
from backend.data_access.user_repo import User

router = APIRouter(prefix="/borrowers", tags=["Portfolio Payments"])


class RecordPortfolioPaymentRequest(BaseModel):
    amount: float
    payment_date: str
    payment_method: str
    notes: Optional[str] = None


@router.get("/{borrower_id}/payments")
def list_portfolio_payments(
    borrower_id: int,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """List all active (non-deleted) payments for a borrower portfolio, ordered by most recent first."""
    rows = session.execute(
        text("""
            SELECT payment_id, borrower_id, recorded_by, amount,
                   payment_date, payment_method, receipt_number, notes, recorded_at
            FROM portfolio_payments
            WHERE borrower_id = :borrower_id AND (is_deleted = 0 OR is_deleted IS NULL)
            ORDER BY payment_date DESC, recorded_at DESC
        """),
        {"borrower_id": borrower_id},
    ).fetchall()

    payments = []
    for row in rows:
        payments.append({
            "payment_id": row.payment_id,
            "borrower_id": row.borrower_id,
            "amount": float(row.amount),
            "payment_date": str(row.payment_date) if row.payment_date else None,
            "payment_method": row.payment_method,
            "receipt_number": row.receipt_number,
            "notes": row.notes,
            "recorded_at": str(row.recorded_at) if row.recorded_at else None,
        })

    return {"success": True, "data": {"items": payments}}


@router.post("/{borrower_id}/payments")
def record_portfolio_payment(
    borrower_id: int,
    body: RecordPortfolioPaymentRequest,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Record a payment against a borrower's portfolio."""
    if body.amount <= 0:
        raise HTTPException(status_code=400, detail={"message": "Amount must be greater than zero"})

    valid_methods = ('Cash', 'Check', 'Bank_Transfer', 'Credit_Card')
    if body.payment_method not in valid_methods:
        raise HTTPException(status_code=400, detail={"message": f"Invalid payment method. Must be one of: {', '.join(valid_methods)}"})

    # Generate a unique receipt number
    receipt_number = f"PP-{uuid.uuid4().hex[:8].upper()}"

    session.execute(
        text("""
            INSERT INTO portfolio_payments
                (borrower_id, recorded_by, amount, payment_date, payment_method, receipt_number, notes)
            VALUES
                (:borrower_id, :recorded_by, :amount, :payment_date, :payment_method, :receipt_number, :notes)
        """),
        {
            "borrower_id": borrower_id,
            "recorded_by": current_user.user_id,
            "amount": body.amount,
            "payment_date": body.payment_date,
            "payment_method": body.payment_method,
            "receipt_number": receipt_number,
            "notes": body.notes,
        },
    )
    session.commit()

    return {"success": True, "data": {"receipt_number": receipt_number, "message": "Payment recorded successfully"}}


@router.delete("/{borrower_id}/payments/{payment_id}")
def delete_portfolio_payment(
    borrower_id: int,
    payment_id: int,
    current_user: User = Depends(require_auth),
    session: Session = Depends(get_db),
):
    """Soft-delete a payment. ADMIN only."""
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail={"message": "Only ADMIN users can delete payments"})

    # Verify payment exists and belongs to borrower
    row = session.execute(
        text("""
            SELECT payment_id FROM portfolio_payments
            WHERE payment_id = :pid AND borrower_id = :bid AND (is_deleted = 0 OR is_deleted IS NULL)
        """),
        {"pid": payment_id, "bid": borrower_id},
    ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail={"message": "Payment not found or already deleted"})

    session.execute(
        text("UPDATE portfolio_payments SET is_deleted = 1 WHERE payment_id = :pid"),
        {"pid": payment_id},
    )
    session.commit()

    return {"success": True, "message": "Payment deleted successfully"}
