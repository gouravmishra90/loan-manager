"""
Portfolio Service — orchestrates portfolio-level business logic.

Primary entry point for event processing, metadata updates, schedule
generation, and portfolio queries. All functions accept an open SQLAlchemy
session and do NOT commit; the caller owns the transaction boundary.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional

from sqlalchemy import text as sa_text

from backend.business_logic.portfolio_calc_engine import (
    AccrualPeriod,
    compute_daily_rate,
    compute_accrued_interest,
    capitalize,
    validate_repayment,
    generate_portfolio_amortization,
    compute_current_value,
    compute_tenure_days,
    compute_portfolio_future_value,
)
from backend.business_logic.id_sequence_service import (
    next_portfolio_display_id,
    next_loan_event_display_id,
)
from backend.data_access import (
    portfolio_event_repo,
    portfolio_amort_repo,
    borrower_repo,
    accrual_ledger_repo,
)


# ── Constants ──────────────────────────────────────────────────────────────────

ALLOWED_EVENT_TYPES = frozenset({
    "DISBURSEMENT",
    "REMOVAL",
    "REPAYMENT",
    "PRINCIPAL_ADJUSTMENT",
    "INTEREST_CAPITALIZATION",
    "METADATA_CHANGE",
})

_MONETARY_PRECISION = Decimal("0.01")

# Event types that represent loan-related events (get a loan_event_display_id)
_LOAN_EVENT_TYPES = frozenset({"DISBURSEMENT", "REMOVAL"})


# ── DTOs ───────────────────────────────────────────────────────────────────────

@dataclass
class PortfolioEventDTO:
    """Data required to record a portfolio event."""
    event_type: str   # DISBURSEMENT | REMOVAL | REPAYMENT | PRINCIPAL_ADJUSTMENT
    event_date: date
    amount: Decimal
    reference_loan_id: Optional[int] = None
    description: Optional[str] = None


@dataclass
class PortfolioMetadataDTO:
    """Fields editable on a portfolio."""
    borrower_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    interest_rate: Optional[Decimal] = None
    interest_rate_frequency: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


# ── Internal Pipeline ──────────────────────────────────────────────────────────

def _process_event_pipeline(
    session,
    borrower_id: int,
    event_date: date,
    event_type: str,
    adjustment_amount: Decimal,
    user_id: int,
    reference_loan_id: Optional[int] = None,
) -> dict:
    """
    Execute the canonical event-processing pipeline.

    Steps:
        1. Retrieve last accrual period end date and closing principal
        2. Compute days_elapsed = (event_date - last_period_end).days
        3. Compute accrued_interest = principal × daily_rate × days_elapsed
        4. Capitalize: new_principal = principal + accrued_interest
        5. Apply adjustment: new_principal += adjustment_amount
        6. Record AccrualPeriod in accrual_ledger
        7. Record PortfolioEvent in portfolio_events
        8. Update borrowers.outstanding_principal = new_principal
        9. Regenerate portfolio amortization schedule
        10. Return updated portfolio state dict
    """
    adjustment_amount = Decimal(str(adjustment_amount))

    # ── Step 1: Retrieve last accrual entry ────────────────────────────────
    portfolio_state = borrower_repo.get_portfolio_state(session, borrower_id)
    portfolio_rate = portfolio_state["portfolio_interest_rate"] if portfolio_state else None

    if portfolio_rate is not None:
        annual_rate = Decimal(str(portfolio_rate))
    else:
        # Fallback: use the most recent loan's rate for this borrower
        stats = borrower_repo.get_portfolio_stats(session, borrower_id)
        rate_from_loan = stats["current_rate"] if stats and stats.get("current_rate") is not None else 0
        annual_rate = Decimal(str(rate_from_loan))
        rate_freq = stats.get("current_rate_frequency", "ANNUAL") if stats else "ANNUAL"
        if rate_freq == "MONTHLY":
            annual_rate = annual_rate * Decimal("12")

    daily_rate = compute_daily_rate(annual_rate)

    ledger = accrual_ledger_repo.get_ledger(session, borrower_id)

    if ledger:
        last_entry = ledger[-1]
        opening_principal = Decimal(str(last_entry.closing_principal))
        # Parse period_end_date (SQLite may return string)
        if isinstance(last_entry.period_end_date, str):
            period_start = date.fromisoformat(last_entry.period_end_date)
        else:
            period_start = last_entry.period_end_date
    else:
        # First event for this borrower — no prior accrual
        opening_principal = Decimal("0.00")
        period_start = event_date

    # ── Step 2: Compute days elapsed ──────────────────────────────────────
    days_elapsed = max((event_date - period_start).days, 0)

    # ── Step 3: Compute accrued interest ──────────────────────────────────
    accrued_interest = compute_accrued_interest(opening_principal, daily_rate, days_elapsed)

    # ── Step 4: Capitalize ────────────────────────────────────────────────
    capitalized_principal = capitalize(opening_principal, accrued_interest)

    # ── Step 5: Apply adjustment ──────────────────────────────────────────
    new_principal = capitalized_principal + adjustment_amount
    new_principal = new_principal.quantize(_MONETARY_PRECISION, rounding=ROUND_HALF_UP)

    # ── Step 6: Record accrual period ─────────────────────────────────────
    period = AccrualPeriod(
        start_date=period_start,
        end_date=event_date,
        opening_principal=opening_principal,
        daily_rate=daily_rate,
        days=days_elapsed,
        accrued_interest=accrued_interest,
        capitalized_amount=accrued_interest,
        closing_principal=new_principal,
    )
    period.trigger_event = event_type  # type: ignore[attr-defined]
    period.trigger_loan_id = reference_loan_id  # type: ignore[attr-defined]

    accrual_ledger_repo.insert_period(session, borrower_id, period)

    # ── Step 7: Record portfolio event ────────────────────────────────────
    event_data = {
        "event_type": event_type,
        "event_date": event_date,
        "amount": str(adjustment_amount),
        "reference_loan_id": reference_loan_id,
        "description": None,
        "created_by": user_id,
    }
    event_id = portfolio_event_repo.insert_event(session, borrower_id, event_data)

    # ── Step 7a: Assign loan_event_display_id for loan-type events ────────
    if event_type in _LOAN_EVENT_TYPES:
        display_id = next_loan_event_display_id(session)
        session.execute(
            sa_text("""
                UPDATE portfolio_events
                SET loan_event_display_id = :display_id
                WHERE event_id = :event_id
            """),
            {"display_id": display_id, "event_id": event_id},
        )

    # ── Step 7b: Assign portfolio_display_id on first disbursement ────────
    if event_type == "DISBURSEMENT":
        # Check if borrower already has a portfolio_display_id
        row = session.execute(
            sa_text("""
                SELECT portfolio_display_id FROM borrowers
                WHERE borrower_id = :borrower_id
            """),
            {"borrower_id": borrower_id},
        ).fetchone()
        if row is None or row.portfolio_display_id is None:
            portfolio_display = next_portfolio_display_id(session)
            session.execute(
                sa_text("""
                    UPDATE borrowers
                    SET portfolio_display_id = :display_id,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE borrower_id = :borrower_id
                """),
                {"display_id": portfolio_display, "borrower_id": borrower_id},
            )

    # ── Step 8: Update outstanding_principal ──────────────────────────────
    borrower_repo.update_portfolio_fields(session, borrower_id, {
        "outstanding_principal": str(new_principal),
    })

    # ── Step 9: Regenerate amortization schedule ──────────────────────────
    _regenerate_schedule(session, borrower_id)

    # ── Step 10: Return updated state ─────────────────────────────────────
    return {
        "borrower_id": borrower_id,
        "event_id": event_id,
        "outstanding_principal": new_principal,
        "event_type": event_type,
        "event_date": str(event_date),
    }


def _regenerate_schedule(session, borrower_id: int) -> None:
    """
    Regenerate the portfolio amortization schedule from current state.

    Fetches the portfolio's start/end dates, principal, rate, and all events,
    then calls the calc engine to generate a new schedule and replaces the
    stored schedule atomically.
    """
    portfolio_state = borrower_repo.get_portfolio_state(session, borrower_id)

    start_date_raw = portfolio_state.get("portfolio_start_date")
    end_date_raw = portfolio_state.get("portfolio_end_date")

    # Cannot generate schedule without both dates
    if not start_date_raw or not end_date_raw:
        return

    # Parse dates (SQLite may return strings)
    if isinstance(start_date_raw, str):
        start_date = date.fromisoformat(start_date_raw)
    else:
        start_date = start_date_raw

    if isinstance(end_date_raw, str):
        end_date = date.fromisoformat(end_date_raw)
    else:
        end_date = end_date_raw

    principal = Decimal(str(portfolio_state["outstanding_principal"]))
    portfolio_rate = portfolio_state["portfolio_interest_rate"] if portfolio_state else None

    if portfolio_rate is not None:
        annual_rate = Decimal(str(portfolio_rate))
    else:
        stats = borrower_repo.get_portfolio_stats(session, borrower_id)
        rate_from_loan = stats["current_rate"] if stats and stats.get("current_rate") is not None else 0
        annual_rate = Decimal(str(rate_from_loan))
        rate_freq = stats.get("current_rate_frequency", "ANNUAL") if stats else "ANNUAL"
        if rate_freq == "MONTHLY":
            annual_rate = annual_rate * Decimal("12")

    # Retrieve all events for schedule generation (excluding deleted loan events)
    events = portfolio_event_repo.list_active_events(session, borrower_id)

    # Convert event amounts to signed principal changes for the amortization engine
    amort_events = []
    for ev in events:
        ev_type = ev["event_type"]
        ev_amount = Decimal(str(ev["amount"])) if ev["amount"] is not None else Decimal("0")

        # The amount stored is the signed adjustment_amount
        amort_events.append({
            "event_date": date.fromisoformat(ev["event_date"]) if isinstance(ev["event_date"], str) else ev["event_date"],
            "amount": ev_amount,
            "event_id": ev["event_id"],
            "created_at": ev["created_at"],
        })

    # Generate the new schedule
    # For the amortization, opening balance is 0 at start_date since events build it up
    entries = generate_portfolio_amortization(
        start_date=start_date,
        end_date=end_date,
        current_principal=Decimal("0.00"),
        annual_rate_pct=annual_rate,
        events=amort_events,
    )

    # Convert PortfolioAmortEntry dataclasses to dicts for the repo
    entry_dicts = []
    for entry in entries:
        entry_dicts.append({
            "entry_type": entry.entry_type,
            "entry_date": entry.entry_date,
            "opening_balance": entry.opening_balance,
            "interest_amount": entry.interest_amount,
            "principal_change": entry.principal_change,
            "closing_balance": entry.closing_balance,
            "event_id": entry.event_id,
        })

    # Replace the stored schedule
    portfolio_amort_repo.replace_schedule(session, borrower_id, entry_dicts)


# ── Public API ─────────────────────────────────────────────────────────────────

def update_portfolio_metadata(
    session, borrower_id: int, user_id: int, role: str, payload: PortfolioMetadataDTO
) -> dict:
    """
    Update portfolio metadata and trigger schedule regeneration if financial
    fields (interest_rate, start_date, end_date) change.

    Requires PORTFOLIO_MANAGER or ADMIN role.

    Auto-Refresh Behavior:
        When interest_rate, start_date, or end_date is changed, the response
        payload SHALL include the fully regenerated amortization schedule
        in the 'amortization_schedule' key.

    Returns dict with updated portfolio state and, when financial fields
    changed, the regenerated amortization schedule.
    """
    # ── Role validation ───────────────────────────────────────────────────
    if role not in ('PORTFOLIO_MANAGER', 'ADMIN'):
        raise PermissionError("Insufficient permissions")

    # ── Determine which fields are being updated ──────────────────────────
    general_fields = {}
    portfolio_fields = {}
    financial_fields_changed = False

    if payload.borrower_name is not None:
        general_fields["borrower_name"] = payload.borrower_name
    if payload.email is not None:
        general_fields["email"] = payload.email
    if payload.phone is not None:
        general_fields["phone"] = payload.phone
    if payload.address is not None:
        general_fields["address"] = payload.address

    if payload.interest_rate is not None:
        portfolio_fields["portfolio_interest_rate"] = str(payload.interest_rate)
        financial_fields_changed = True
    if payload.interest_rate_frequency is not None:
        portfolio_fields["portfolio_interest_rate_frequency"] = payload.interest_rate_frequency
        financial_fields_changed = True
    if payload.start_date is not None:
        portfolio_fields["portfolio_start_date"] = str(payload.start_date)
        financial_fields_changed = True
    if payload.end_date is not None:
        portfolio_fields["portfolio_end_date"] = str(payload.end_date)
        financial_fields_changed = True

    # ── Persist general borrower fields ───────────────────────────────────
    if general_fields:
        borrower_repo.update(session, borrower_id, general_fields)

    # ── Persist portfolio-level fields ────────────────────────────────────
    if portfolio_fields:
        borrower_repo.update_portfolio_fields(session, borrower_id, portfolio_fields)

    # ── Propagate interest rate/frequency to all active loans ─────────────
    if payload.interest_rate is not None or payload.interest_rate_frequency is not None:
        loan_update_fields = {}
        if payload.interest_rate is not None:
            loan_update_fields["interest_rate"] = float(payload.interest_rate)
        if payload.interest_rate_frequency is not None:
            loan_update_fields["interest_rate_frequency"] = payload.interest_rate_frequency

        if loan_update_fields:
            set_clauses = ", ".join(f"{k} = :{k}" for k in loan_update_fields)
            loan_update_fields["borrower_id"] = borrower_id
            session.execute(
                sa_text(f"""
                    UPDATE loans
                    SET {set_clauses}, updated_at = CURRENT_TIMESTAMP
                    WHERE borrower_id = :borrower_id AND is_deleted = FALSE
                """),
                loan_update_fields,
            )

    # ── Propagate end_date to maturity_date and recalculate loan_term_months ──
    if payload.end_date is not None:
        new_end = payload.end_date if isinstance(payload.end_date, date) else date.fromisoformat(str(payload.end_date))

        # Update maturity_date on all active loans
        session.execute(
            sa_text("""
                UPDATE loans
                SET maturity_date = :end_date, updated_at = CURRENT_TIMESTAMP
                WHERE borrower_id = :borrower_id AND is_deleted = FALSE
            """),
            {"end_date": str(new_end), "borrower_id": borrower_id},
        )

        # Recalculate loan_term_months for each loan based on its start_date
        loans = borrower_repo.get_loans_for_borrower(session, borrower_id)
        for loan_row in loans:
            if loan_row.is_deleted:
                continue
            loan_start = loan_row.start_date
            if loan_start:
                if isinstance(loan_start, str):
                    loan_start = date.fromisoformat(loan_start)
                term_months = (new_end.year - loan_start.year) * 12 + (new_end.month - loan_start.month)
                if term_months < 1:
                    term_months = 1
                session.execute(
                    sa_text("""
                        UPDATE loans
                        SET loan_term_months = :term, updated_at = CURRENT_TIMESTAMP
                        WHERE loan_id = :loan_id
                    """),
                    {"term": term_months, "loan_id": loan_row.loan_id},
                )

    # ── Regenerate schedule and record event if financial fields changed ──
    if financial_fields_changed:
        _regenerate_schedule(session, borrower_id)

        # Record METADATA_CHANGE event
        event_data = {
            "event_type": "METADATA_CHANGE",
            "event_date": date.today(),
            "amount": None,
            "reference_loan_id": None,
            "description": "Financial metadata updated",
            "created_by": user_id,
        }
        portfolio_event_repo.insert_event(session, borrower_id, event_data)

    # ── Build response ────────────────────────────────────────────────────
    portfolio_state = borrower_repo.get_portfolio_state(session, borrower_id)

    result = {
        "borrower_id": portfolio_state["borrower_id"],
        "portfolio_interest_rate": portfolio_state["portfolio_interest_rate"],
        "portfolio_start_date": portfolio_state["portfolio_start_date"],
        "portfolio_end_date": portfolio_state["portfolio_end_date"],
        "portfolio_status": portfolio_state["portfolio_status"],
        "outstanding_principal": portfolio_state["outstanding_principal"],
        "financial_fields_changed": financial_fields_changed,
    }

    # Include regenerated schedule when financial fields changed (auto-refresh)
    if financial_fields_changed:
        result["amortization_schedule"] = portfolio_amort_repo.get_schedule(
            session, borrower_id
        )

    return result


def record_portfolio_event(
    session, borrower_id: int, user_id: int, event: PortfolioEventDTO
) -> dict:
    """
    Process a portfolio event through the accrual-capitalize-adjust pipeline.

    Validates the event, computes the signed adjustment amount, then delegates
    to the internal pipeline.

    Returns dict with updated portfolio state:
        borrower_id, event_id, outstanding_principal, event_type, event_date
    """
    # ── Validate event_type ───────────────────────────────────────────────
    if event.event_type not in ALLOWED_EVENT_TYPES:
        raise ValueError(
            f"Invalid event_type '{event.event_type}'. "
            f"Must be one of: {', '.join(sorted(ALLOWED_EVENT_TYPES))}"
        )

    amount = Decimal(str(event.amount))

    # ── Validate amount based on event type ───────────────────────────────
    if event.event_type == "DISBURSEMENT":
        if amount <= Decimal("0"):
            raise ValueError("Disbursement amount must be greater than 0.")

    if event.event_type == "REPAYMENT":
        if amount <= Decimal("0"):
            raise ValueError("Repayment amount must be greater than 0.")

    # ── Compute signed adjustment_amount ──────────────────────────────────
    if event.event_type == "DISBURSEMENT":
        adjustment_amount = amount
    elif event.event_type == "REMOVAL":
        adjustment_amount = -amount
    elif event.event_type == "REPAYMENT":
        adjustment_amount = -amount
    elif event.event_type == "PRINCIPAL_ADJUSTMENT":
        adjustment_amount = amount  # can be positive or negative
    elif event.event_type == "INTEREST_CAPITALIZATION":
        adjustment_amount = amount
    else:
        adjustment_amount = Decimal("0")

    # ── Pre-pipeline validations that need current state ──────────────────
    portfolio_state = borrower_repo.get_portfolio_state(session, borrower_id)
    portfolio_rate = portfolio_state["portfolio_interest_rate"] if portfolio_state else None

    if portfolio_rate is not None:
        annual_rate = Decimal(str(portfolio_rate))
    else:
        # Fallback: use the most recent loan's rate for this borrower
        stats = borrower_repo.get_portfolio_stats(session, borrower_id)
        rate_from_loan = stats["current_rate"] if stats and stats.get("current_rate") is not None else 0
        annual_rate = Decimal(str(rate_from_loan))
        # Convert monthly rate to annual if needed
        rate_freq = stats.get("current_rate_frequency", "ANNUAL") if stats else "ANNUAL"
        if rate_freq == "MONTHLY":
            annual_rate = annual_rate * Decimal("12")

    daily_rate = compute_daily_rate(annual_rate)

    # Get current principal (from last accrual or borrower record)
    ledger = accrual_ledger_repo.get_ledger(session, borrower_id)
    if ledger:
        last_entry = ledger[-1]
        current_principal = Decimal(str(last_entry.closing_principal))
        if isinstance(last_entry.period_end_date, str):
            last_period_end = date.fromisoformat(last_entry.period_end_date)
        else:
            last_period_end = last_entry.period_end_date
    else:
        current_principal = Decimal("0.00")
        last_period_end = event.event_date

    # Compute accrued interest up to event_date for validation purposes
    days_elapsed = max((event.event_date - last_period_end).days, 0)
    accrued_interest = compute_accrued_interest(current_principal, daily_rate, days_elapsed)

    # After capitalization, the principal becomes:
    capitalized = capitalize(current_principal, accrued_interest)

    # ── REPAYMENT validation ──────────────────────────────────────────────
    if event.event_type == "REPAYMENT":
        # validate_repayment checks repayment against principal + accrued_interest
        # After capitalization, all interest is already in the principal
        # So we validate against capitalized principal (which = principal + accrued_interest)
        validate_repayment(
            principal=current_principal,
            accrued_interest=accrued_interest,
            repayment_amount=amount,
        )

    # ── REMOVAL validation ────────────────────────────────────────────────
    if event.event_type == "REMOVAL":
        resulting_principal = capitalized + adjustment_amount
        if resulting_principal < Decimal("0"):
            raise ValueError(
                "Operation would result in negative balance. "
                f"Current capitalized principal is {capitalized}, "
                f"removal amount is {amount}."
            )

    # ── Execute pipeline ──────────────────────────────────────────────────
    return _process_event_pipeline(
        session=session,
        borrower_id=borrower_id,
        event_date=event.event_date,
        event_type=event.event_type,
        adjustment_amount=adjustment_amount,
        user_id=user_id,
        reference_loan_id=event.reference_loan_id,
    )


def get_portfolio_detail(session, borrower_id: int) -> dict:
    """
    Return full portfolio state including computed tenure, future value, and current_value.

    Fetches portfolio state from the borrower record, then computes:
    - tenure_days: (end_date - start_date).days via compute_tenure_days
    - future_value: projected value at end_date using daily compounding
    - current_value: outstanding_principal + accrued interest since last event

    Returns dict with all portfolio fields plus computed metrics.
    """
    portfolio_state = borrower_repo.get_portfolio_state(session, borrower_id)

    if portfolio_state is None:
        return None

    # ── Parse dates (SQLite may return strings) ───────────────────────────
    start_date_raw = portfolio_state.get("portfolio_start_date")
    end_date_raw = portfolio_state.get("portfolio_end_date")

    start_date = None
    end_date = None

    if start_date_raw is not None:
        if isinstance(start_date_raw, str):
            start_date = date.fromisoformat(start_date_raw)
        else:
            start_date = start_date_raw

    if end_date_raw is not None:
        if isinstance(end_date_raw, str):
            end_date = date.fromisoformat(end_date_raw)
        else:
            end_date = end_date_raw

    # ── Compute tenure_days ───────────────────────────────────────────────
    if start_date is not None and end_date is not None:
        tenure_days = compute_tenure_days(start_date, end_date)
    else:
        tenure_days = None

    # ── Compute future_value ──────────────────────────────────────────────
    principal = Decimal(str(portfolio_state["outstanding_principal"])) if portfolio_state["outstanding_principal"] is not None else Decimal("0.00")
    rate = Decimal(str(portfolio_state["portfolio_interest_rate"])) if portfolio_state["portfolio_interest_rate"] is not None else Decimal("0.00")
    today = date.today()

    if end_date is not None and end_date > today:
        future_value = compute_portfolio_future_value(
            current_principal=principal,
            annual_rate_pct=rate,
            from_date=today,
            to_date=end_date,
        )
    elif start_date is None or end_date is None:
        future_value = Decimal("0.00")
    else:
        # end_date is today or in the past — FV equals current principal
        future_value = principal.quantize(Decimal("0.01"))

    # ── Compute current_value ─────────────────────────────────────────────
    # Determine last_event_date from the last accrual ledger entry or portfolio_start_date
    ledger = accrual_ledger_repo.get_ledger(session, borrower_id)

    if ledger:
        last_entry = ledger[-1]
        if isinstance(last_entry.period_end_date, str):
            last_event_date = date.fromisoformat(last_entry.period_end_date)
        else:
            last_event_date = last_entry.period_end_date
    elif start_date is not None:
        last_event_date = start_date
    else:
        last_event_date = today

    current_value = compute_current_value(
        outstanding_principal=principal,
        annual_rate_pct=rate,
        last_event_date=last_event_date,
        today=today,
    )

    # ── Build response ────────────────────────────────────────────────────
    return {
        "borrower_id": portfolio_state["borrower_id"],
        "portfolio_interest_rate": portfolio_state["portfolio_interest_rate"],
        "portfolio_start_date": portfolio_state["portfolio_start_date"],
        "portfolio_end_date": portfolio_state["portfolio_end_date"],
        "portfolio_status": portfolio_state["portfolio_status"],
        "outstanding_principal": portfolio_state["outstanding_principal"],
        "tenure_days": tenure_days,
        "future_value": future_value,
        "current_value": current_value,
        "monthly_projection_url": f"/api/v1/borrowers/{borrower_id}/monthly-projection",
    }


def get_portfolio_amortization(session, borrower_id: int) -> List[dict]:
    """
    Return the current portfolio-level amortization schedule.

    Wraps portfolio_amort_repo.get_schedule to retrieve the stored schedule
    entries ordered by entry_date.

    Returns list of dicts with keys: entry_id, borrower_id, entry_type,
    entry_date, opening_balance, interest_amount, principal_change,
    closing_balance, event_id, created_at.
    """
    return portfolio_amort_repo.get_schedule(session, borrower_id)


def get_dashboard_portfolios(session, managed_by: int = None) -> dict:
    """
    Return portfolios with their current_value and the aggregate
    sum of all current_values.

    If managed_by is provided, only returns borrowers owned by that manager.

    current_value is computed using the period projection engine (generate_period_projection),
    which is the same method used on the individual borrower portfolio page.
    This ensures the Dashboard Portfolio Value matches the sum of individual
    borrower Current Values.

    Returns dict with:
        - 'portfolios': list of portfolio dicts each including 'current_value'
        - 'total_current_value': Decimal sum of all portfolio current_values
    """
    from backend.data_access import borrower_repo, portfolio_event_repo
    from backend.business_logic.portfolio_calc_engine import LoanSummary, generate_period_projection

    # ── Fetch portfolios, scoped by managed_by if provided ─────────────────
    if managed_by is not None:
        rows = session.execute(
            sa_text("""
                SELECT borrower_id, portfolio_display_id, borrower_name,
                       outstanding_principal, portfolio_interest_rate,
                       portfolio_interest_rate_frequency,
                       portfolio_status, portfolio_start_date, portfolio_end_date
                FROM borrowers
                WHERE managed_by = :managed_by
                ORDER BY borrower_name ASC
            """),
            {"managed_by": managed_by},
        ).fetchall()
    else:
        rows = session.execute(
            sa_text("""
                SELECT borrower_id, portfolio_display_id, borrower_name,
                       outstanding_principal, portfolio_interest_rate,
                       portfolio_interest_rate_frequency,
                       portfolio_status, portfolio_start_date, portfolio_end_date
                FROM borrowers
                ORDER BY borrower_name ASC
            """)
        ).fetchall()

    today = date.today()
    portfolios = []
    total_current_value = Decimal("0.00")

    for row in rows:
        borrower_id = row.borrower_id
        outstanding_principal = Decimal(str(row.outstanding_principal)) if row.outstanding_principal is not None else Decimal("0.00")

        # Compute current_value using the projection engine (same as borrower portfolio page)
        current_value = _compute_borrower_current_value(
            session=session,
            borrower_id=borrower_id,
            today=today,
            portfolio_interest_rate=row.portfolio_interest_rate,
            portfolio_interest_rate_frequency=getattr(row, 'portfolio_interest_rate_frequency', None),
            portfolio_end_date=getattr(row, 'portfolio_end_date', None),
            outstanding_principal=outstanding_principal,
        )

        total_current_value += current_value

        portfolios.append({
            "borrower_id": borrower_id,
            "portfolio_display_id": row.portfolio_display_id,
            "borrower_name": row.borrower_name,
            "outstanding_principal": outstanding_principal,
            "current_value": current_value,
            "portfolio_status": row.portfolio_status,
        })

    return {
        "portfolios": portfolios,
        "total_current_value": total_current_value.quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        ),
    }


def _compute_borrower_current_value(
    session,
    borrower_id: int,
    today: date,
    portfolio_interest_rate,
    portfolio_interest_rate_frequency,
    portfolio_end_date,
    outstanding_principal: Decimal,
) -> Decimal:
    """
    Compute a borrower's current_value using the period projection engine.

    This matches the logic in borrower_routes._compute_projection_value,
    using today as the end_date so we get the closing balance as of now.
    Falls back to outstanding_principal if projection cannot be generated.
    """
    from backend.data_access import borrower_repo, portfolio_event_repo
    from backend.business_logic.portfolio_calc_engine import LoanSummary, generate_period_projection

    loan_rows = borrower_repo.get_loans_for_borrower(session, borrower_id)
    if not loan_rows:
        return outstanding_principal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # Determine effective annual rate (prefer portfolio-level, else loan-weighted avg)
    effective_annual_rate = None
    rate_frequency = "ANNUAL"
    if portfolio_interest_rate is not None:
        effective_annual_rate = Decimal(str(portfolio_interest_rate))
        rate_frequency = portfolio_interest_rate_frequency or "ANNUAL"
    else:
        total_principal = sum(Decimal(str(r.principal)) for r in loan_rows if not r.is_deleted)
        if total_principal > Decimal("0"):
            effective_annual_rate = sum(
                Decimal(str(r.principal)) * Decimal(str(r.interest_rate))
                for r in loan_rows if not r.is_deleted
            ) / total_principal
            most_recent = max(
                (r for r in loan_rows if not r.is_deleted),
                key=lambda r: r.created_at if r.created_at else '',
                default=None,
            )
            if most_recent and most_recent.interest_rate_frequency:
                rate_frequency = most_recent.interest_rate_frequency
        else:
            effective_annual_rate = Decimal("0")

    # Convert monthly rate to annual for the projection engine
    if rate_frequency == "MONTHLY" and effective_annual_rate:
        effective_annual_rate = effective_annual_rate * Decimal("12")

    # Build LoanSummary objects
    loans = []
    for r in loan_rows:
        if r.is_deleted:
            continue
        start = r.start_date
        if isinstance(start, str):
            start = date.fromisoformat(start)
        maturity = r.maturity_date
        if isinstance(maturity, str):
            maturity = date.fromisoformat(maturity)
        created = r.created_at
        if isinstance(created, str):
            created = date.fromisoformat(created[:10])
        elif hasattr(created, "date"):
            created = created.date() if callable(getattr(created, "date")) else created
        loans.append(LoanSummary(
            loan_id=r.loan_id,
            principal=Decimal(str(r.principal)),
            start_date=start,
            maturity_date=maturity,
            interest_rate=Decimal(str(r.interest_rate)),
            created_at=created,
        ))

    if not loans:
        return outstanding_principal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    # Fetch portfolio events and payments
    events = portfolio_event_repo.list_active_events(session, borrower_id)
    payment_rows = session.execute(
        sa_text("SELECT payment_date, amount FROM portfolio_payments WHERE borrower_id = :bid AND (is_deleted = 0 OR is_deleted IS NULL) ORDER BY payment_date"),
        {"bid": borrower_id},
    ).fetchall()
    all_events = list(events)
    for pr in payment_rows:
        pd = pr.payment_date
        if isinstance(pd, str):
            pd = date.fromisoformat(pd)
        all_events.append({"event_type": "REPAYMENT", "event_date": pd, "amount": pr.amount})

    try:
        period_rows = generate_period_projection(
            borrower_id=borrower_id,
            loans=loans,
            portfolio_end_date=today,
            effective_annual_rate=effective_annual_rate,
            portfolio_events=all_events if all_events else None,
        )
        if period_rows:
            return Decimal(str(period_rows[-1].closing_balance)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except Exception:
        pass

    # Fallback to outstanding_principal
    return outstanding_principal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
