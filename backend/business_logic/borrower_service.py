"""
Borrower service — business logic for borrower portfolio management.

Handles borrower creation, selection, and portfolio statistics
including Future Value calculations.

All functions accept an open SQLAlchemy session and do NOT commit;
the caller (route handler) owns the transaction boundary.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from fastapi import HTTPException

from backend.data_access import borrower_repo
from backend.data_access.borrower_repo import Borrower, BorrowerPortfolio, PagedResult
from backend.utils.error_codes import NOT_FOUND, VALIDATION_ERROR


# ── DTOs ──────────────────────────────────────────────────────────────────────

@dataclass
class CreateBorrowerDTO:
    """Fields required to create a new borrower."""
    borrower_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None


# ── Future Value Calculation ──────────────────────────────────────────────────

def calculate_future_value(
    principal: Decimal,
    annual_rate: Decimal,
    frequency: str,
    term_months: int,
) -> Decimal:
    """
    Calculate compound future value.

    Formula: FV = P × (1 + r/n)^(n×t)

    Args:
        principal:    Loan amount (Decimal).
        annual_rate:  Interest rate as percentage (e.g., 6.5 for 6.5%).
                      If frequency is MONTHLY, this is the monthly rate —
                      we convert to annual for the compound formula.
        frequency:    "MONTHLY" or "ANNUAL" — indicates how rate is specified.
        term_months:  Loan duration in months.

    Returns:
        Future value as Decimal rounded to 2 decimal places.

    If frequency == "MONTHLY":
        The given rate is monthly, so annual_rate_actual = rate * 12
        Compounding n = 12 (monthly)
    If frequency == "ANNUAL":
        The given rate is annual
        Compounding n = 1 (annual) OR 12 (monthly compounding of annual rate)
        We use n = 12 for monthly compounding of annual rate.
    """
    if principal <= 0 or term_months <= 0:
        return Decimal("0.00")

    P = Decimal(str(principal))
    rate_pct = Decimal(str(annual_rate))

    if rate_pct <= 0:
        return P  # No interest, FV = principal

    if frequency == "MONTHLY":
        # Rate given is monthly; annual = monthly * 12
        annual_rate_decimal = (rate_pct * Decimal("12")) / Decimal("100")
        n = Decimal("12")  # Compound monthly
    else:
        # Rate given is annual
        annual_rate_decimal = rate_pct / Decimal("100")
        n = Decimal("12")  # Compound monthly (standard)

    t = Decimal(str(term_months)) / Decimal("12")  # Time in years

    # FV = P × (1 + r/n)^(n×t)
    rate_per_period = annual_rate_decimal / n
    exponent = n * t

    # Use float for power calculation, then convert back to Decimal
    rate_factor = Decimal(str((1 + float(rate_per_period)) ** float(exponent)))
    fv = P * rate_factor

    return fv.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# ── Portfolio Statistics ──────────────────────────────────────────────────────

def calculate_current_value(
    principal: Decimal,
    annual_rate: Decimal,
    frequency: str,
    start_date,
) -> Decimal:
    """
    Calculate compound value as of today (elapsed time from start_date to now).

    Uses the same compound formula as FV but with elapsed months instead of full term.
    If the loan hasn't started yet (start_date in the future), returns principal.
    """
    if principal <= 0:
        return Decimal("0.00")

    today = date.today()
    if start_date is None:
        return Decimal(str(principal)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # Parse start_date if it's a string
    if isinstance(start_date, str):
        try:
            start_date = date.fromisoformat(start_date)
        except (ValueError, TypeError):
            return Decimal(str(principal)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    if today <= start_date:
        return Decimal(str(principal)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # Calculate elapsed months
    elapsed_months = (today.year - start_date.year) * 12 + (today.month - start_date.month)
    if elapsed_months <= 0:
        return Decimal(str(principal)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    return calculate_future_value(principal, annual_rate, frequency, elapsed_months)


def get_portfolio_with_fv(session, borrower_id: int) -> dict:
    """
    Get borrower portfolio statistics including computed Future Value.

    Returns dict with all portfolio fields.
    Prefers portfolio-level fields (from borrowers table) over loan-aggregated
    values when they exist, so that edits via the metadata endpoint are reflected.
    """
    borrower = borrower_repo.get_by_id(session, borrower_id)
    if not borrower:
        raise HTTPException(status_code=404, detail=NOT_FOUND)

    stats = borrower_repo.get_portfolio_stats(session, borrower_id)

    # Get portfolio-level overrides (set via Edit Borrower Details)
    portfolio_state = borrower_repo.get_portfolio_state(session, borrower_id)

    # Prefer portfolio-level fields when they exist
    current_rate = stats["current_rate"]
    current_rate_frequency = stats["current_rate_frequency"]
    loan_start_date = stats["loan_start_date"]
    loan_end_date = stats["loan_end_date"]

    if portfolio_state:
        if portfolio_state.get("portfolio_interest_rate") is not None:
            current_rate = portfolio_state["portfolio_interest_rate"]
        if portfolio_state.get("portfolio_interest_rate_frequency"):
            current_rate_frequency = portfolio_state["portfolio_interest_rate_frequency"]
        if portfolio_state.get("portfolio_start_date"):
            loan_start_date = portfolio_state["portfolio_start_date"]
        if portfolio_state.get("portfolio_end_date"):
            loan_end_date = portfolio_state["portfolio_end_date"]

    # Calculate Future Value and Current Value for the portfolio
    # Use portfolio-level rate/frequency/dates when available for FV/CV calculations
    future_value = Decimal("0.00")
    current_value = Decimal("0.00")
    if stats["total_principal"] > 0 and current_rate is not None:
        # Determine the effective rate and frequency for calculations
        effective_rate = Decimal(str(current_rate))
        effective_frequency = current_rate_frequency or 'ANNUAL'

        # Calculate term in months from portfolio dates if both are available
        portfolio_term_months = None
        if loan_start_date and loan_end_date:
            try:
                start_dt = date.fromisoformat(str(loan_start_date)) if isinstance(loan_start_date, str) else loan_start_date
                end_dt = date.fromisoformat(str(loan_end_date)) if isinstance(loan_end_date, str) else loan_end_date
                portfolio_term_months = (end_dt.year - start_dt.year) * 12 + (end_dt.month - start_dt.month)
                if portfolio_term_months <= 0:
                    portfolio_term_months = None
            except (ValueError, TypeError, AttributeError):
                portfolio_term_months = None

        # Determine effective start date for current value
        effective_start_date = loan_start_date

        # Get all active loans to calculate combined FV and current value
        loans = borrower_repo.get_loans_for_borrower(session, borrower_id)
        for loan_row in loans:
            if loan_row.is_deleted:
                continue

            loan_principal = Decimal(str(loan_row.principal))

            # For FV: use portfolio rate/frequency and portfolio-derived term if available
            term = portfolio_term_months if portfolio_term_months else int(loan_row.loan_term_months)
            loan_fv = calculate_future_value(
                principal=loan_principal,
                annual_rate=effective_rate,
                frequency=effective_frequency,
                term_months=term,
            )
            future_value += loan_fv

            # For CV: use portfolio rate/frequency and portfolio start date
            loan_cv = calculate_current_value(
                principal=loan_principal,
                annual_rate=effective_rate,
                frequency=effective_frequency,
                start_date=effective_start_date or loan_row.start_date,
            )
            current_value += loan_cv

    # Deduct total portfolio payments from FV and CV
    from sqlalchemy import text as _text
    total_payments_row = session.execute(
        _text("SELECT COALESCE(SUM(amount), 0) AS total FROM portfolio_payments WHERE borrower_id = :bid AND (is_deleted = 0 OR is_deleted IS NULL)"),
        {"bid": borrower_id},
    ).fetchone()
    total_payments = Decimal(str(total_payments_row.total)) if total_payments_row else Decimal("0.00")
    future_value = max(future_value - total_payments, Decimal("0.00"))
    current_value = max(current_value - total_payments, Decimal("0.00"))

    return {
        "borrower_id": borrower.borrower_id,
        "borrower_name": borrower.borrower_name,
        "email": borrower.email,
        "phone": borrower.phone,
        "address": borrower.address,
        "total_principal": stats["total_principal"],
        "active_loan_count": stats["active_loan_count"],
        "current_rate": current_rate,
        "current_rate_frequency": current_rate_frequency,
        "loan_start_date": loan_start_date,
        "loan_end_date": loan_end_date,
        "future_value": float(future_value),
        "current_value": float(current_value),
        "created_at": borrower.created_at,
        "updated_at": borrower.updated_at,
    }


# ── Public service functions ──────────────────────────────────────────────────

def create_borrower(session, payload: CreateBorrowerDTO, managed_by: Optional[int] = None) -> Borrower:
    """
    Validate and create a new borrower record.

    Args:
        session:    Active SQLAlchemy session.
        payload:    CreateBorrowerDTO with borrower details.
        managed_by: User ID of the portfolio manager who owns this borrower.

    Raises:
        HTTPException(400): if borrower_name is empty.

    Returns:
        The newly created Borrower.
    """
    if not payload.borrower_name or not payload.borrower_name.strip():
        raise HTTPException(
            status_code=400,
            detail={
                "code": VALIDATION_ERROR,
                "message": "Borrower name is required",
                "fields": {"borrower_name": "Must not be empty"},
            },
        )

    data = {
        "borrower_name": payload.borrower_name.strip(),
        "email": payload.email,
        "phone": payload.phone,
        "address": payload.address,
        "managed_by": managed_by,
    }

    return borrower_repo.create(session, data)


def select_or_create_borrower(
    session,
    borrower_id: Optional[int],
    borrower_data: dict,
    managed_by: Optional[int] = None,
) -> Borrower:
    """
    Select an existing borrower or create a new one.

    If borrower_id is provided:
        - Fetch the existing borrower
        - Update their info with any provided data (name, email, phone, address)
        - Return the updated borrower

    If borrower_id is None:
        - Create a new borrower from borrower_data, assigned to managed_by
        - Return the new borrower

    Args:
        session:       Active SQLAlchemy session.
        borrower_id:   Existing borrower ID (or None for new).
        borrower_data: Dict with borrower fields (borrower_name, email, phone, address).
        managed_by:    User ID of the portfolio manager creating the borrower.

    Raises:
        HTTPException(404): if borrower_id is provided but not found.
        HTTPException(400): if no borrower_id and name is missing.

    Returns:
        The selected or created Borrower.
    """
    if borrower_id:
        borrower = borrower_repo.get_by_id(session, borrower_id)
        if not borrower:
            raise HTTPException(status_code=404, detail=NOT_FOUND)

        # Update borrower info if any fields are provided
        update_fields = {}
        if borrower_data.get("borrower_name"):
            update_fields["borrower_name"] = borrower_data["borrower_name"]
        if borrower_data.get("email") is not None:
            update_fields["email"] = borrower_data["email"]
        if borrower_data.get("phone") is not None:
            update_fields["phone"] = borrower_data["phone"]
        if borrower_data.get("address") is not None:
            update_fields["address"] = borrower_data["address"]

        if update_fields:
            borrower = borrower_repo.update(session, borrower_id, update_fields)

        return borrower
    else:
        # Create a new borrower
        name = borrower_data.get("borrower_name", "").strip()
        if not name:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": VALIDATION_ERROR,
                    "message": "Borrower name is required when creating a new borrower",
                    "fields": {"borrower_name": "Must not be empty"},
                },
            )
        dto = CreateBorrowerDTO(
            borrower_name=name,
            email=borrower_data.get("email"),
            phone=borrower_data.get("phone"),
            address=borrower_data.get("address"),
        )
        return create_borrower(session, dto, managed_by=managed_by)


def search_borrowers(session, query: str) -> list:
    """
    Search borrowers by name for autocomplete.

    Args:
        session: Active SQLAlchemy session.
        query:   Search string.

    Returns:
        List of matching Borrower objects (max 20).
    """
    if not query or not query.strip():
        return []
    return borrower_repo.search(session, query.strip())


def list_borrower_portfolios(
    session,
    page: int = 1,
    page_size: int = 25,
    search_query: str = None,
    managed_by: Optional[int] = None,
) -> PagedResult:
    """
    List borrower portfolios with computed Future Value.

    If managed_by is set (PORTFOLIO_MANAGER), only returns that manager's borrowers.
    Returns PagedResult with BorrowerPortfolio items that include FV.
    """
    result = borrower_repo.list_portfolios(session, page, page_size, search_query, managed_by=managed_by)

    # Calculate FV for each borrower portfolio
    for portfolio in result.items:
        if portfolio.total_principal > 0 and portfolio.current_rate is not None:
            # Get loans for this borrower to calculate total FV
            loans = borrower_repo.get_loans_for_borrower(session, portfolio.borrower_id)
            total_fv = Decimal("0.00")
            for loan_row in loans:
                if loan_row.is_deleted:
                    continue
                loan_fv = calculate_future_value(
                    principal=Decimal(str(loan_row.principal)),
                    annual_rate=Decimal(str(loan_row.interest_rate)),
                    frequency=getattr(loan_row, 'interest_rate_frequency', 'ANNUAL') or 'ANNUAL',
                    term_months=int(loan_row.loan_term_months),
                )
                total_fv += loan_fv
            portfolio.future_value = float(total_fv)

    return result


def get_latest_rate_for_borrower(session, borrower_id: int) -> Optional[dict]:
    """
    Return {interest_rate, interest_rate_frequency} from the most recent
    non-deleted loan for a borrower.

    Used for auto-populating the interest rate field when an existing
    borrower is selected during loan creation.

    Args:
        session:     Active SQLAlchemy session.
        borrower_id: The borrower's primary key.

    Returns:
        Dict with 'interest_rate' (float) and 'interest_rate_frequency' (str),
        or None if no non-deleted loans exist for the borrower.
    """
    return borrower_repo.get_latest_rate(session, borrower_id)


def get_borrower(session, borrower_id: int) -> Borrower:
    """
    Get a borrower by ID.

    Raises:
        HTTPException(404): if borrower not found.

    Returns:
        The Borrower object.
    """
    borrower = borrower_repo.get_by_id(session, borrower_id)
    if not borrower:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return borrower


# ── Common Maturity Date Management ──────────────────────────────────────────

def update_common_maturity_date(session, borrower_id: int, new_maturity) -> None:
    """
    Set common_maturity_date on borrower and propagate to all active loans.

    Updates the borrower's common_maturity_date column to new_maturity,
    then updates the maturity_date field on ALL active (non-deleted) loans
    for that borrower to match.

    Args:
        session:      Active SQLAlchemy session.
        borrower_id:  The borrower's primary key.
        new_maturity: The new common maturity date (date object).

    Requirements: 4.2, 4.3, 4.4, 4.7
    """
    from sqlalchemy import text

    # Update the borrower's common_maturity_date
    borrower_repo.update_common_maturity_date(session, borrower_id, new_maturity)

    # Propagate to all active (non-deleted) loans for this borrower
    session.execute(
        text("""
            UPDATE loans
            SET maturity_date = :maturity_date,
                updated_at = CURRENT_TIMESTAMP
            WHERE borrower_id = :borrower_id AND is_deleted = FALSE
        """),
        {"borrower_id": borrower_id, "maturity_date": new_maturity},
    )


def recalculate_common_maturity_after_deletion(session, borrower_id: int) -> None:
    """
    After loan deletion, recompute common_maturity_date from remaining loans.

    Finds the most recently created (by created_at) remaining active loan
    and uses its maturity_date as the new common maturity. If no active loans
    remain, sets common_maturity_date to NULL.

    Args:
        session:     Active SQLAlchemy session.
        borrower_id: The borrower's primary key.

    Requirements: 4.5, 4.6
    """
    from sqlalchemy import text

    # Find the most recently created active loan's maturity_date
    row = session.execute(
        text("""
            SELECT maturity_date
            FROM loans
            WHERE borrower_id = :borrower_id AND is_deleted = FALSE
            ORDER BY created_at DESC
            LIMIT 1
        """),
        {"borrower_id": borrower_id},
    ).fetchone()

    if row is None:
        # No active loans remain — set to NULL (Requirement 4.6)
        borrower_repo.update_common_maturity_date(session, borrower_id, None)
    else:
        # Set common maturity to the most recently created loan's maturity
        new_maturity = row.maturity_date
        update_common_maturity_date(session, borrower_id, new_maturity)
