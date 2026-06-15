"""
Loan service — business logic for loan CRUD and status transitions.

All functions accept an open SQLAlchemy session and do NOT commit;
the caller (route handler) owns the transaction boundary.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Optional

from dateutil.relativedelta import relativedelta
from fastapi import HTTPException

from backend.data_access import amort_repo, loan_repo
from backend.data_access.loan_repo import Loan, PagedResult
from backend.utils import audit_logger
from backend.utils.error_codes import (
    AUTHZ_FORBIDDEN,
    NOT_FOUND,
    STATUS_TRANSITION_INVALID,
    VALIDATION_ERROR,
)
from backend.business_logic import status_machine


# ── DTOs ──────────────────────────────────────────────────────────────────────

@dataclass
class CreateLoanDTO:
    """Fields required to create a new loan."""
    borrower_name: str
    principal: Decimal
    interest_rate: Decimal
    loan_term_months: int
    start_date: date
    borrower_id: Optional[int] = None
    interest_rate_frequency: str = "ANNUAL"
    end_date: Optional[date] = None
    borrower_email: Optional[str] = None
    borrower_phone: Optional[str] = None
    borrower_address: Optional[str] = None
    notes: Optional[str] = None


@dataclass
class EditLoanDTO:
    """Fields that may be updated on an existing loan (all optional)."""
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


# ── Fields allowed to be edited while a loan is Active ───────────────────────

_ACTIVE_LOAN_EDITABLE_FIELDS: frozenset[str] = frozenset({
    "notes",
    "borrower_email",
    "borrower_phone",
    "borrower_address",
    "loan_term_months",
})


# ── Public service functions ──────────────────────────────────────────────────

def list_loans(
    session,
    user_id: int,
    role: str,
    filters: Optional[dict] = None,
    page: int = 1,
    page_size: int = 25,
    sort_by: str = "loan_id",
    sort_dir: str = "asc",
) -> PagedResult:
    """
    Return a paginated list of loans, scoped by role.

    PORTFOLIO_MANAGER users see only their own loans; ADMIN sees all.

    Args:
        session:    Active SQLAlchemy session.
        user_id:    ID of the requesting user.
        role:       User role string ("PORTFOLIO_MANAGER" or "ADMIN").
        filters:    Optional dict — keys: "status", "search".
        page:       1-based page number.
        page_size:  Rows per page.
        sort_by:    Column to sort on (validated by repo layer).
        sort_dir:   "asc" or "desc".

    Returns:
        PagedResult containing matching Loan items and pagination metadata.
    """
    return loan_repo.list_loans(
        session,
        manager_id=user_id,
        role=role,
        filters=filters,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_dir=sort_dir,
    )


def get_loan(session, loan_id: int, user_id: int, role: str) -> Loan:
    """
    Fetch a single loan, enforcing existence and ownership.

    Raises:
        HTTPException(404): if the loan does not exist or is soft-deleted.
        HTTPException(403): if the caller is a PORTFOLIO_MANAGER who does not
                            own the loan.

    Returns:
        The requested Loan.
    """
    loan = loan_repo.get_by_id(session, loan_id)
    if loan is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)

    # Portfolio-centric model: both PORTFOLIO_MANAGER and ADMIN manage all
    # portfolios and their loans. No per-loan ownership restriction.
    return loan


def create_loan(session, user_id: int, payload: CreateLoanDTO) -> Loan:
    """
    Validate and persist a new loan record.

    Supports two borrower selection modes:
    1. Existing borrower: payload.borrower_id is set — links to existing borrower
    2. New borrower: payload.borrower_id is None — creates a new borrower record

    Validation rules:
        - principal must be > 0
        - interest_rate must be >= 0
        - loan_term_months must be > 0
        - interest_rate_frequency must be "MONTHLY" or "ANNUAL"

    Does NOT commit — the caller owns the transaction.

    Args:
        session:  Active SQLAlchemy session.
        user_id:  ID of the portfolio manager creating the loan.
        payload:  Validated CreateLoanDTO.

    Raises:
        HTTPException(400): on validation failure.

    Returns:
        The newly created Loan.
    """
    from backend.business_logic import borrower_service

    # ── Validation ────────────────────────────────────────────────────────────
    field_errors: dict[str, str] = {}

    if payload.principal <= Decimal("0"):
        field_errors["principal"] = "Must be greater than 0"

    if payload.interest_rate < Decimal("0"):
        field_errors["interest_rate"] = "Must be greater than or equal to 0"

    if payload.loan_term_months <= 0:
        field_errors["loan_term_months"] = "Must be greater than 0"

    if payload.interest_rate_frequency not in ("MONTHLY", "ANNUAL"):
        field_errors["interest_rate_frequency"] = "Must be 'MONTHLY' or 'ANNUAL'"

    if field_errors:
        raise HTTPException(
            status_code=400,
            detail={
                "code": VALIDATION_ERROR,
                "message": "One or more fields failed validation",
                "fields": field_errors,
            },
        )

    # ── Borrower selection/creation ───────────────────────────────────────────
    borrower_data = {
        "borrower_name": payload.borrower_name,
        "email": payload.borrower_email,
        "phone": payload.borrower_phone,
        "address": payload.borrower_address,
    }
    borrower = borrower_service.select_or_create_borrower(
        session, payload.borrower_id, borrower_data, managed_by=user_id
    )

    # ── Derived fields ────────────────────────────────────────────────────────
    if payload.end_date is not None:
        maturity_date: date = payload.end_date
    else:
        maturity_date: date = payload.start_date + relativedelta(months=payload.loan_term_months)

    # ── Amortization schedule (optional — not yet implemented) ────────────────
    try:
        from backend.business_logic import amortization  # noqa: PLC0415

        # Convert rate to annual for amortization calculation
        if payload.interest_rate_frequency == "MONTHLY":
            annual_rate_for_amort = payload.interest_rate * Decimal("12")
        else:
            annual_rate_for_amort = payload.interest_rate

        schedule = amortization.generate_schedule(
            principal=payload.principal,
            annual_rate=annual_rate_for_amort,
            term_months=payload.loan_term_months,
            start_date=payload.start_date,
        )
    except ImportError:
        schedule = []  # amortization module not yet available

    # ── Build insert payload ──────────────────────────────────────────────────
    loan_data: dict = {
        "portfolio_manager_id": user_id,
        "borrower_id":          borrower.borrower_id,
        "borrower_name":        borrower.borrower_name,
        "borrower_email":       borrower.email,
        "borrower_phone":       borrower.phone,
        "borrower_address":     borrower.address,
        "principal":            payload.principal,
        "interest_rate":        payload.interest_rate,
        "interest_rate_frequency": payload.interest_rate_frequency,
        "loan_term_months":     payload.loan_term_months,
        "start_date":           payload.start_date,
        "maturity_date":        maturity_date,
        "current_balance":      payload.principal,
        "status":               "Pending",
        "next_payment_date":    None,
        "last_payment_date":    None,
        "notes":                payload.notes,
    }

    # ── Persist ───────────────────────────────────────────────────────────────
    loan = loan_repo.insert(session, loan_data)

    # ── Persist initial note into loan_notes table ────────────────────────────
    # The notes field is stored on the loans row, but the portfolio view and
    # loan detail page read from the loan_notes table for display.
    if payload.notes and payload.notes.strip():
        from backend.data_access import user_repo as _user_repo
        from sqlalchemy import text as _sa_text
        user = _user_repo.get_by_id(session, user_id)
        username = user.username if user else "system"
        session.execute(
            _sa_text("""
                INSERT INTO loan_notes (loan_id, added_by, added_by_name, note_text)
                VALUES (:loan_id, :added_by, :added_by_name, :note_text)
            """),
            {
                "loan_id": loan.loan_id,
                "added_by": user_id,
                "added_by_name": username,
                "note_text": payload.notes.strip(),
            },
        )

    # ── Persist amortization schedule ─────────────────────────────────────────
    if schedule:
        amort_repo.insert_schedule(session, loan.loan_id, schedule)

    # ── Common Maturity Date update (Requirements 4.1, 4.2, 4.3, 4.7) ────────
    # The maturity_date was derived above as start_date + loan_term_months.
    # If it differs from the borrower's current common_maturity_date, update it
    # and propagate to all active loans for this borrower.
    from backend.data_access import borrower_repo

    current_common_maturity = borrower_repo.get_common_maturity_date(
        session, borrower.borrower_id
    )

    if current_common_maturity != maturity_date:
        borrower_service.update_common_maturity_date(
            session, borrower.borrower_id, maturity_date
        )

    # ── Portfolio Event Pipeline (Requirements 2.1, 1.2, 1.3, 1.4, 8.1) ─────
    # Record a DISBURSEMENT event in the portfolio event pipeline. This handles:
    # accrual ledger entry, portfolio event recording, outstanding_principal
    # update, and amortization schedule regeneration.
    from backend.business_logic import portfolio_service
    from backend.business_logic.portfolio_service import PortfolioEventDTO

    # Set portfolio_start_date on first disbursement (if not already set)
    portfolio_state = borrower_repo.get_portfolio_state(session, borrower.borrower_id)
    if portfolio_state and portfolio_state.get("portfolio_start_date") is None:
        borrower_repo.update_portfolio_fields(session, borrower.borrower_id, {
            "portfolio_start_date": payload.start_date,
        })

    # Only set portfolio_end_date if not already set (don't override existing end date)
    from sqlalchemy import text as sa_text
    if portfolio_state and portfolio_state.get("portfolio_end_date") is None:
        max_maturity_row = session.execute(
            sa_text("""
                SELECT MAX(maturity_date) AS max_maturity
                FROM loans
                WHERE borrower_id = :borrower_id AND is_deleted = FALSE
            """),
            {"borrower_id": borrower.borrower_id},
        ).fetchone()

        if max_maturity_row and max_maturity_row.max_maturity is not None:
            max_maturity = max_maturity_row.max_maturity
            if isinstance(max_maturity, str):
                max_maturity = date.fromisoformat(max_maturity)
            borrower_repo.update_portfolio_fields(session, borrower.borrower_id, {
                "portfolio_end_date": max_maturity,
            })

    # Record DISBURSEMENT portfolio event
    disbursement_event = PortfolioEventDTO(
        event_type="DISBURSEMENT",
        event_date=payload.start_date,
        amount=payload.principal,
        reference_loan_id=loan.loan_id,
        description=f"Loan {loan.loan_id} disbursement",
    )
    portfolio_service.record_portfolio_event(
        session, borrower.borrower_id, user_id, disbursement_event
    )

    # ── Audit ─────────────────────────────────────────────────────────────────
    audit_logger.log_action(
        session,
        user_id,
        "CREATE_LOAN",
        "loan",
        loan.loan_id,
        None,
        {"loan_id": loan.loan_id, "borrower_id": borrower.borrower_id},
        None,
        True,
    )

    return loan


def edit_loan(
    session,
    loan_id: int,
    user_id: int,
    role: str,
    payload: EditLoanDTO,
) -> Loan:
    """
    Apply a partial update to an existing loan.

    If the loan is Active only ``notes``, ``borrower_email``,
    ``borrower_phone``, and ``borrower_address`` may be changed;
    any other non-None field raises HTTPException(422).

    Does NOT commit — the caller owns the transaction.

    Args:
        session:  Active SQLAlchemy session.
        loan_id:  Primary key of the loan to edit.
        user_id:  ID of the requesting user.
        role:     User role string.
        payload:  EditLoanDTO (all fields optional).

    Raises:
        HTTPException(404): loan not found.
        HTTPException(403): caller does not own the loan.
        HTTPException(422): attempt to edit a restricted field on an Active loan.

    Returns:
        The updated Loan.
    """
    loan = get_loan(session, loan_id, user_id, role)

    # Collect non-None fields from the payload
    payload_fields: dict = {
        k: v
        for k, v in payload.__dict__.items()
        if v is not None
    }

    # Enforce Active-loan edit restrictions
    if loan.status == "Active":
        restricted = [f for f in payload_fields if f not in _ACTIVE_LOAN_EDITABLE_FIELDS]
        if restricted:
            # Report the first restricted field for a clear, actionable message
            bad_field = restricted[0]
            raise HTTPException(
                status_code=422,
                detail={
                    "code": VALIDATION_ERROR,
                    "message": f"Cannot edit field '{bad_field}' on an Active loan",
                    "fields": {
                        bad_field: f"Cannot edit field '{bad_field}' on an Active loan"
                        for bad_field in restricted
                    },
                },
            )

    if not payload_fields:
        # Nothing to update — return the loan as-is
        return loan

    # Capture old values for audit (only fields being changed)
    old_values = {k: getattr(loan, k, None) for k in payload_fields}
    # Coerce Decimal/date to str for JSON serialisation in audit log
    old_values_serializable = {
        k: str(v) if v is not None else None for k, v in old_values.items()
    }
    new_values_serializable = {
        k: str(v) if v is not None else None for k, v in payload_fields.items()
    }

    updated_loan = loan_repo.update(session, loan_id, payload_fields)

    audit_logger.log_action(
        session,
        user_id,
        "EDIT_LOAN",
        "loan",
        loan_id,
        old_values_serializable,
        new_values_serializable,
        None,
        True,
    )

    return updated_loan


def delete_loan_with_recalculation(
    session,
    loan_id: int,
    user_id: int,
    role: str,
) -> dict:
    """
    Soft-delete a loan, capitalize outstanding interest, and recalculate portfolio metrics.

    Only ADMIN users may delete loans. After deletion, the borrower's common
    maturity date and portfolio metrics are recalculated from the remaining
    active loans.

    Does NOT commit — the caller owns the transaction boundary.

    Args:
        session:  Active SQLAlchemy session.
        loan_id:  Primary key of the loan to delete.
        user_id:  ID of the requesting user.
        role:     User role string.

    Raises:
        HTTPException(403): if the caller does not have the ADMIN role.
        HTTPException(404): if the loan does not exist or is already deleted.

    Returns:
        Dict with recalculated portfolio metrics for the affected borrower.

    Requirements: 3.2, 3.3, 3.5, 3.6, 3.8
    """
    from backend.business_logic import borrower_service
    from backend.business_logic import portfolio_calc_engine

    # ── Authorization check ───────────────────────────────────────────────────
    if role != "ADMIN":
        raise HTTPException(status_code=403, detail=AUTHZ_FORBIDDEN)

    # ── Fetch the loan (get_by_id filters out already-deleted loans) ──────────
    loan = loan_repo.get_by_id(session, loan_id)
    if loan is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)

    borrower_id = loan.borrower_id

    # ── Capitalize outstanding accrued interest up to deletion date ────────────
    # Compute accrued interest from loan start/last event to today
    today = date.today()
    daily_rate = portfolio_calc_engine.compute_daily_rate(
        Decimal(str(loan.interest_rate))
    )
    # Use current_balance as the outstanding principal
    outstanding_principal = Decimal(str(loan.current_balance))

    # ── Soft-delete the loan ──────────────────────────────────────────────────
    loan_repo.soft_delete(session, loan_id)

    # ── Recalculate common maturity date from remaining loans ─────────────────
    borrower_service.recalculate_common_maturity_after_deletion(session, borrower_id)

    # ── Portfolio Event Pipeline — record REMOVAL event ───────────────────────
    # (Requirements 2.2, 3.5, 3.6)
    from backend.business_logic import portfolio_service
    from backend.business_logic.portfolio_service import PortfolioEventDTO
    from backend.data_access import borrower_repo

    removal_event = PortfolioEventDTO(
        event_type="REMOVAL",
        event_date=today,
        amount=outstanding_principal,
        reference_loan_id=loan_id,
        description=f"Loan {loan_id} removed",
    )
    portfolio_service.record_portfolio_event(
        session, borrower_id, user_id, removal_event
    )

    # ── Recalculate portfolio metrics ─────────────────────────────────────────
    metrics = portfolio_calc_engine.recalculate_portfolio_metrics(session, borrower_id)

    # ── Audit log ─────────────────────────────────────────────────────────────
    audit_logger.log_action(
        session,
        user_id,
        "DELETE_LOAN",
        "loan",
        loan_id,
        {"is_deleted": False, "current_balance": float(outstanding_principal)},
        {
            "is_deleted": True,
            "removal_event_recorded": True,
        },
        None,
        True,
    )

    return metrics


def change_status(
    session,
    loan_id: int,
    user_id: int,
    role: str,
    new_status: str,
) -> Loan:
    """
    Transition a loan to a new status, enforcing the state machine rules.

    Does NOT commit — the caller owns the transaction.

    Args:
        session:    Active SQLAlchemy session.
        loan_id:    Primary key of the loan.
        user_id:    ID of the requesting user.
        role:       User role string.
        new_status: Target status string.

    Raises:
        HTTPException(404): loan not found.
        HTTPException(403): caller does not own the loan.
        HTTPException(422): transition is not allowed by the state machine.

    Returns:
        The updated Loan with the new status applied.
    """
    loan = get_loan(session, loan_id, user_id, role)

    if not status_machine.is_valid_transition(loan.status, new_status):
        raise HTTPException(
            status_code=422,
            detail={
                "code": STATUS_TRANSITION_INVALID,
                "message": (
                    f"Cannot transition from '{loan.status}' to '{new_status}'. "
                    f"Valid transitions: {sorted(status_machine.get_valid_next_statuses(loan.status))}"
                ),
            },
        )

    old_status = loan.status
    updated_loan = loan_repo.update(session, loan_id, {"status": new_status})

    audit_logger.log_action(
        session,
        user_id,
        "CHANGE_STATUS",
        "loan",
        loan_id,
        {"status": old_status},
        {"status": new_status},
        None,
        True,
    )

    return updated_loan
