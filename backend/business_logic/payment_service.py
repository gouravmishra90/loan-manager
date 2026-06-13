"""
Payment service — business logic for recording loan payments.

All functions accept an open SQLAlchemy session and do NOT commit;
the caller (route handler) owns the transaction boundary.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from dateutil.relativedelta import relativedelta
from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.data_access import loan_repo, payment_repo
from backend.data_access.loan_repo import Loan
from backend.data_access.payment_repo import Payment
from backend.data_access import amort_repo
from backend.utils import audit_logger
from backend.utils.error_codes import (
    NOT_FOUND,
    AUTHZ_FORBIDDEN,
    PAYMENT_EXCEEDS_BALANCE,
    VALIDATION_ERROR,
)
from backend.business_logic.loan_service import get_loan


# ── DTO ───────────────────────────────────────────────────────────────────────

@dataclass
class RecordPaymentDTO:
    """Fields required to record a payment."""
    amount: Decimal
    payment_date: date
    payment_method: str   # 'Cash' | 'Check' | 'Bank_Transfer' | 'Credit_Card'


# ── Helper ────────────────────────────────────────────────────────────────────

def _quantize(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# ── Public API ────────────────────────────────────────────────────────────────

VALID_PAYMENT_METHODS = frozenset({"Cash", "Check", "Bank_Transfer", "Credit_Card"})


def record_payment(
    session: Session,
    loan_id: int,
    user_id: int,
    role: str,
    payload: RecordPaymentDTO,
    ip_address: str = None,
) -> Payment:
    """
    Record a payment against an existing loan.

    Steps:
        1. Validate the payment amount (> 0, <= current_balance)
        2. Validate payment_method is one of the allowed values
        3. Calculate accrued interest since last_payment_date using daily rate
        4. Split payment into interest_applied + principal_applied
        5. Update loan current_balance, last_payment_date, next_payment_date
        6. Mark the corresponding amortization schedule row as paid
        7. If new balance <= 0: change status to Paid_Off
        8. Insert payment record into payments table
        9. Write audit log

    Does NOT commit — the caller owns the transaction.

    Args:
        session:    Active SQLAlchemy session.
        loan_id:    Primary key of the loan.
        user_id:    ID of the user recording the payment.
        role:       User role string.
        payload:    RecordPaymentDTO with amount, payment_date, payment_method.
        ip_address: Optional IP for audit log.

    Raises:
        HTTPException(404): loan not found.
        HTTPException(403): caller doesn't own the loan.
        HTTPException(400): validation errors (bad amount, bad method).
        HTTPException(422): amount exceeds balance.

    Returns:
        The created Payment record.
    """
    # ── 1. Fetch and verify loan ──────────────────────────────────────────────
    loan = get_loan(session, loan_id, user_id, role)

    # ── 2. Validate payment method ───────────────────────────────────────────
    if payload.payment_method not in VALID_PAYMENT_METHODS:
        raise HTTPException(
            status_code=400,
            detail={
                "code": VALIDATION_ERROR,
                "message": f"Invalid payment method: {payload.payment_method}",
                "fields": {"payment_method": f"Must be one of: {sorted(VALID_PAYMENT_METHODS)}"},
            },
        )

    # ── 3. Validate amount ────────────────────────────────────────────────────
    amount = Decimal(str(payload.amount))
    current_balance = Decimal(str(loan.current_balance))

    if amount <= Decimal("0"):
        raise HTTPException(
            status_code=400,
            detail={
                "code": VALIDATION_ERROR,
                "message": "Payment amount must be greater than zero",
                "fields": {"amount": "Must be greater than 0"},
            },
        )

    if amount > current_balance:
        raise HTTPException(
            status_code=422,
            detail={
                "code": PAYMENT_EXCEEDS_BALANCE,
                "message": f"Payment amount ({amount}) exceeds current balance ({current_balance})",
            },
        )

    # ── 4. Calculate interest accrued since last payment ──────────────────────
    # Use daily rate formula from design:
    # daily_rate = annual_rate / 36500
    # accrued_interest = balance * daily_rate * days_elapsed
    annual_rate = Decimal(str(loan.interest_rate))
    daily_rate = annual_rate / Decimal("36500")

    last_payment = loan.last_payment_date
    if last_payment is None:
        # If no previous payment, use start_date
        last_payment = loan.start_date

    # Handle date parsing (SQLite may return strings)
    if isinstance(last_payment, str):
        from datetime import datetime as dt
        last_payment = dt.strptime(last_payment, "%Y-%m-%d").date()

    payment_date = payload.payment_date
    days_elapsed = (payment_date - last_payment).days
    if days_elapsed < 0:
        days_elapsed = 0  # don't allow negative interest

    accrued_interest = _quantize(current_balance * daily_rate * days_elapsed)

    # ── 5. Split payment into interest and principal ──────────────────────────
    interest_applied = min(accrued_interest, amount)
    principal_applied = _quantize(amount - interest_applied)
    interest_applied = _quantize(interest_applied)

    # ── 6. Calculate new balance ──────────────────────────────────────────────
    new_balance = _quantize(current_balance - principal_applied)
    if new_balance < Decimal("0"):
        new_balance = Decimal("0.00")

    # ── 7. Update loan fields ─────────────────────────────────────────────────
    update_fields = {
        "current_balance": str(new_balance),
        "last_payment_date": str(payment_date),
    }

    # Calculate next_payment_date (one month from payment_date)
    next_payment = payment_date + relativedelta(months=1)
    update_fields["next_payment_date"] = str(next_payment)

    # If fully paid off, set status to Paid_Off
    if new_balance <= Decimal("0"):
        update_fields["status"] = "Paid_Off"

    loan_repo.update(session, loan_id, update_fields)

    # ── 8. Mark amortization schedule row as paid ─────────────────────────────
    # Find the next unpaid row and mark it
    schedule = amort_repo.get_schedule(session, loan_id)
    for srow in schedule:
        if not srow.is_paid:
            amort_repo.mark_paid(session, srow.schedule_id)
            break  # only mark one row per payment

    # ── 9. Insert payment record ──────────────────────────────────────────────
    payment_data = {
        "loan_id":           loan_id,
        "recorded_by":       user_id,
        "amount":            amount,
        "principal_applied": principal_applied,
        "interest_applied":  interest_applied,
        "payment_date":      payment_date,
        "payment_method":    payload.payment_method,
    }
    payment = payment_repo.insert(session, payment_data)

    # ── 10. Audit log ─────────────────────────────────────────────────────────
    audit_logger.log_action(
        session,
        user_id,
        "RECORD_PAYMENT",
        "payment",
        payment.payment_id,
        {"balance_before": str(current_balance)},
        {"balance_after": str(new_balance), "amount": str(amount)},
        ip_address,
        True,
    )

    return payment
